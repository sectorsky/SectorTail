"""
スケジューラ「タスク」タブ拡張 第2回 — 通知・外部連携タスクの実行ハンドラ。

実装対象:
  - notify       : 通知センターへ送信 (NotificationService 経由)
  - webhook      : 汎用 Webhook (HTTP POST/etc. を任意 URL に送信)
  - http_request : 任意 HTTP リクエスト (Webhook と役割を分離)

責務:
  - httpx (既存依存) で HTTP 送信
  - ステータスコードベースで成否判定 (>=400 を失敗扱い)
  - リクエスト / レスポンス / ログ / エラーで秘匿情報をマスキングする
  - Notification.detail に "通知タスク" として識別できる情報を残す
  - 1 ファイル 300 行程度を目安に notify / webhook / http_request を分担

第3回で Discord 送信を追加するときは、本ファイルに `_h_discord_send` を追加するか、
別ファイル task_handler_discord.py を新設して @register で配線するだけで済む。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import httpx

from .task_handlers import TaskExecContext, TaskExecResult, register
from .task_normalize import MASK as _MASK
from .task_normalize import is_sensitive_key

logger = logging.getLogger(__name__)


# ===========================================================================
# notify — 通知センター送信
# ===========================================================================
_NOTIFY_TYPE = "schedule_task_notify"
_NOTIFY_CATEGORIES = ("info", "warning", "error", "success")


@register("notify")
async def _h_notify(ctx: TaskExecContext) -> TaskExecResult:
    """通知センターに 1 件の通知を作成する。

    必須:
      params.title : 通知タイトル
      params.body  : 通知本文
    任意:
      params.category : info / warning / error / success
    """
    from services.notification_service import NotificationService

    title = str(ctx.params.get("title") or "").strip()
    body = str(ctx.params.get("body") or "").strip()
    if not title:
        return TaskExecResult(ok=False, message="notify_title_required")
    if not body:
        return TaskExecResult(ok=False, message="notify_body_required")

    category = str(ctx.params.get("category") or "info").strip().lower()
    if category not in _NOTIFY_CATEGORIES:
        category = "info"

    detail_payload: dict[str, Any] = {
        "category": category,
        "source": "scheduler_task",
        "task_label": ctx.task.get("label") or "",
        "run_mode": ctx.run_mode,
        "origin_notif_id": ctx.notif_id,
        "profile_id": getattr(ctx.profile, "id", None),
        "profile_name": getattr(ctx.profile, "name", ""),
    }

    try:
        notif = await NotificationService.create(
            ctx.db,
            type=_NOTIFY_TYPE,
            title=title,
            message=body,
            detail=json.dumps(detail_payload, ensure_ascii=False),
            server_id=ctx.server_id,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("notify task failed to create notification: %s", exc)
        return TaskExecResult(ok=False, message=f"notify_failed:{exc}")

    # 通知タスクは即座に完了状態にする (内部処理が完結している)
    try:
        await NotificationService.update(
            ctx.db,
            notif.id,
            progress=100,
            status="success",
            message=body,
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("notify task: status update failed (non-fatal): %s", exc)

    return TaskExecResult(
        ok=True,
        message="notify_sent",
        detail={
            "notification_id": notif.id,
            "category": category,
            "title": title,
            # body は履歴で確認できるよう残すが、ログマスキング層で処理される
            "body_preview": body[:200],
        },
    )


# ===========================================================================
# HTTP 系共通ヘルパー
# ===========================================================================
def _headers_to_dict(headers_raw: Any) -> dict[str, str]:
    """フォームの headers (list[{name,value}] or dict) を dict に揃える。"""
    out: dict[str, str] = {}
    if isinstance(headers_raw, list):
        for item in headers_raw:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("key") or "").strip()
            value = item.get("value")
            if not name:
                continue
            out[name] = "" if value is None else str(value)
    elif isinstance(headers_raw, dict):
        for k, v in headers_raw.items():
            if not k:
                continue
            out[str(k)] = "" if v is None else str(v)
    return out


def _safe_headers_for_log(headers: dict[str, str]) -> dict[str, str]:
    """ログ / detail 用に Authorization 等をマスクしたヘッダー dict を返す。"""
    safe: dict[str, str] = {}
    for k, v in headers.items():
        if v and is_sensitive_key(k):
            safe[k] = _MASK
        else:
            safe[k] = v
    return safe


def _safe_url_for_log(url: str) -> str:
    """URL のクエリ文字列にある token 系を伏字化する。"""
    if not url or "?" not in url:
        return url
    try:
        base, qs = url.split("?", 1)
        pairs: list[str] = []
        for pair in qs.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                if v and is_sensitive_key(k):
                    v = _MASK
                pairs.append(f"{k}={v}")
            else:
                pairs.append(pair)
        return base + "?" + "&".join(pairs)
    except Exception:  # noqa: BLE001
        return url


def _coerce_body(body_raw: Any, content_type: str) -> tuple[Optional[bytes], Optional[dict[str, Any]]]:
    """body を Content-Type に応じて (raw_bytes, json_payload) に分けて返す。

    返却:
      - application/json かつ body が JSON として解釈できれば json_payload
      - それ以外は raw_bytes として渡す
    """
    if body_raw is None or body_raw == "":
        return None, None
    text = body_raw if isinstance(body_raw, str) else json.dumps(body_raw, ensure_ascii=False)
    ct = (content_type or "").lower()
    if "json" in ct:
        try:
            return None, json.loads(text)
        except Exception:  # noqa: BLE001
            # JSON として読めなければ raw 送信にフォールバック
            return text.encode("utf-8"), None
    return text.encode("utf-8"), None


async def _send_http(
    *,
    method: str,
    url: str,
    headers: dict[str, str],
    body_bytes: Optional[bytes],
    json_payload: Optional[dict[str, Any]],
    timeout: float,
) -> tuple[Optional[int], Optional[str], Optional[str]]:
    """HTTP リクエストを送信して (status_code, response_text, error) を返す。"""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            req_kwargs: dict[str, Any] = {
                "method": method,
                "url": url,
                "headers": headers or None,
            }
            if json_payload is not None:
                req_kwargs["json"] = json_payload
            elif body_bytes is not None:
                req_kwargs["content"] = body_bytes
            response = await client.request(**req_kwargs)
        text = response.text
        # 長すぎるレスポンス本文は履歴で扱いづらいので切り詰める
        if isinstance(text, str) and len(text) > 2000:
            text = text[:2000] + "...(truncated)"
        return int(response.status_code), text, None
    except httpx.TimeoutException as exc:
        return None, None, f"timeout:{exc}"
    except httpx.HTTPError as exc:
        return None, None, f"http_error:{exc}"
    except Exception as exc:  # noqa: BLE001
        return None, None, f"error:{exc}"


def _build_http_result(
    *,
    method: str,
    url: str,
    headers: dict[str, str],
    status: Optional[int],
    response_text: Optional[str],
    error: Optional[str],
) -> TaskExecResult:
    """共通の TaskExecResult 構築。秘匿情報は必ずマスク済み値で詰める。"""
    detail: dict[str, Any] = {
        "method": method,
        "url": _safe_url_for_log(url),
        "request_headers": _safe_headers_for_log(headers),
        "status_code": status,
    }
    if response_text is not None:
        detail["response_preview"] = response_text
    if error:
        detail["error"] = error
        return TaskExecResult(ok=False, message=f"http_failed:{error}", detail=detail)
    if status is None:
        return TaskExecResult(ok=False, message="http_no_response", detail=detail)
    ok = status < 400
    return TaskExecResult(
        ok=ok,
        message=f"http_{status}",
        detail=detail,
    )


# ===========================================================================
# webhook — 汎用 Webhook
# ===========================================================================
@register("webhook")
async def _h_webhook(ctx: TaskExecContext) -> TaskExecResult:
    """汎用 Webhook 送信。Discord 専用機能は含まない。"""
    params = ctx.params
    url = str(params.get("url") or "").strip()
    if not url:
        return TaskExecResult(ok=False, message="url_required")
    method = str(params.get("method") or "POST").upper().strip()
    content_type = str(params.get("content_type") or "application/json").strip()
    timeout = max(1, int(params.get("timeout_seconds") or 15))

    headers = _headers_to_dict(params.get("headers"))
    # Content-Type を明示
    if content_type and not any(k.lower() == "content-type" for k in headers.keys()):
        headers["Content-Type"] = content_type

    body_bytes, json_payload = _coerce_body(params.get("body"), content_type)

    status, response_text, error = await _send_http(
        method=method,
        url=url,
        headers=headers,
        body_bytes=body_bytes,
        json_payload=json_payload,
        timeout=float(timeout),
    )
    return _build_http_result(
        method=method,
        url=url,
        headers=headers,
        status=status,
        response_text=response_text,
        error=error,
    )


# ===========================================================================
# http_request — 任意外部 API 向け汎用 HTTP リクエスト
# ===========================================================================
@register("http_request")
async def _h_http_request(ctx: TaskExecContext) -> TaskExecResult:
    """汎用 HTTP リクエスト。Webhook と役割を分離する。

    初期実装ではレスポンス評価はステータスコード中心 (>=400 で失敗)。
    """
    params = ctx.params
    url = str(params.get("url") or "").strip()
    if not url:
        return TaskExecResult(ok=False, message="url_required")
    method = str(params.get("method") or "GET").upper().strip()
    timeout = max(1, int(params.get("timeout_seconds") or 30))

    headers = _headers_to_dict(params.get("headers"))
    # Content-Type の判定は header 明示優先 / 無ければ application/json と仮定
    explicit_ct = next(
        (v for k, v in headers.items() if k.lower() == "content-type"),
        None,
    )
    ct_for_body = explicit_ct or "application/json"
    body_bytes, json_payload = _coerce_body(params.get("body"), ct_for_body)

    status, response_text, error = await _send_http(
        method=method,
        url=url,
        headers=headers,
        body_bytes=body_bytes,
        json_payload=json_payload,
        timeout=float(timeout),
    )
    return _build_http_result(
        method=method,
        url=url,
        headers=headers,
        status=status,
        response_text=response_text,
        error=error,
    )

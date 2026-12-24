# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task handlers for in-app notifications and outbound HTTP/Webhook request dispatches.
JA: アプリ内通知センター通知および外部HTTP/Webhookリクエスト送信タスクの実行ハンドラ。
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
_NOTIFY_TYPE = "automation_message"
_NOTIFY_CATEGORIES = ("info", "warning", "error", "success")


@register("notify")
async def _h_notify(ctx: TaskExecContext) -> TaskExecResult:
    """
    EN: Dispatch in-app notification center message with title, body, and severity level.
    JA: タイトル、本文、重要度レベルを指定してアプリ内通知センターに通知を作成する。
    """
    from services.notification_service import NotificationService, notified_members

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
        "source": "automation_task",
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
            member_ids=None if ctx.server_id else await notified_members(ctx.db, ctx.profile),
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
    """
    EN: Normalize HTTP headers from form list or dictionary representations into a unified dictionary.
    JA: フォーム配列または辞書形式のHTTPヘッダー定義を正規化された辞書へ変換する。
    """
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
    """
    EN: Mask sensitive header values such as Authorization tokens for execution audit logs.
    JA: 実行監査ログ向けにAuthorizationトークンなどの機密ヘッダー値を安全にマスクする。
    """
    safe: dict[str, str] = {}
    for k, v in headers.items():
        if v and is_sensitive_key(k):
            safe[k] = _MASK
        else:
            safe[k] = v
    return safe


def _safe_url_for_log(url: str) -> str:
    """
    EN: Mask sensitive token query parameters from URL strings for logging and execution history.
    JA: ログおよび実行履歴向けにURLクエリパラメータ内の機密トークン文字列を安全に伏字化する。
    """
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
    """
    EN: Convert request body into appropriate raw bytes and content type headers.
    JA: リクエストボディをContent-Typeヘッダーに応じて適切な生バイト列へ変換する。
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
    """
    EN: Asynchronously send HTTP request and return status code, response snippet, and latency.
    JA: HTTPリクエストを非同期送信し、ステータスコード、レスポンス抜粋、およびレイテンシを返す。
    """
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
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
    """
    EN: Assemble standardized TaskExecResult ensuring credentials and secrets are masked.
    JA: 機密情報が安全にマスクされた標準形式のTaskExecResult結果オブジェクトを構築する。
    """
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
    """
    EN: Execute generic outgoing webhook task dispatching payload to configured endpoint URL.
    JA: 設定されたエンドポイントURLへペイロードを配信する汎用Webhook送信タスクを実行する。
    """
    params = ctx.params
    url = str(params.get("url") or "").strip()
    if not url:
        return TaskExecResult(ok=False, message="url_required")

    # EN: Protect local loopback, link-local, and private subnets against SSRF dispatch exploitation.
    # JA: ループバックやプライベートIP宛てのSSRF不正送信を遮断するため、送信先URLを検証する。
    from services.webhook_guard import validate_webhook_url

    is_safe, reason = await validate_webhook_url(url, resolve_dns=True)
    if not is_safe:
        return TaskExecResult(ok=False, message=f"ssrf_rejected:{reason}")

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
    """
    EN: Execute custom HTTP request task supporting methods, headers, query parameters, and body payloads.
    JA: HTTPメソッド、ヘッダー、クエリパラメータ、およびボディをサポートするカスタムHTTPタスクを実行する。
    """
    params = ctx.params
    url = str(params.get("url") or "").strip()
    if not url:
        return TaskExecResult(ok=False, message="url_required")

    # EN: Protect local loopback, link-local, and private subnets against SSRF dispatch exploitation.
    # JA: ループバックやプライベートIP宛てのSSRF不正送信を遮断するため、送信先URLを検証する。
    from services.webhook_guard import validate_webhook_url

    is_safe, reason = await validate_webhook_url(url, resolve_dns=True)
    if not is_safe:
        return TaskExecResult(ok=False, message=f"ssrf_rejected:{reason}")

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

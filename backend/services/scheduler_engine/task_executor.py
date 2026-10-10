"""
スケジューラの「タスク」実行パイプライン (第2回拡張版)。

[第1回拡張]
  ・タスク配列を共通メタ付きの新形式 (task_normalize.normalize_task) で受ける。
  ・有効/無効・並び順・失敗時継続可否・再試行・タイムアウトを反映する逐次実行へ。
  ・taskType ごとの実行は task_handlers レジストリへ完全に委譲し、本ファイルから
    if 連鎖を排除する (後続回のタスク追加が register デコレータ 1 行で済むように)。
  ・実行種別 (通常 / 手動 / テスト安全 / テスト本番 / 補償) を run_mode で表現する
    余地を持たせる。第1回では "normal" 経路のみ通すが、引数として保存可能にする。
  ・実行ログ・通知・履歴に流す値は task_normalize.mask_task_for_log を必ず経由し、
    秘匿情報 (token/secret/password 系) が露出しないようにする。

[第2回拡張]
  ・実行履歴 (Notification.detail) に run_mode と各タスクの実行種別を必ず記録する。
  ・wait タスクや HTTP/Webhook タスクの逐次実行が整合するよう、ハンドラ完了後の
    detail もマスキング層を経由してから保存する。
  ・通知送信 (notify) タスクは別 type の通知レコードとして履歴に残り、本パイプライン
    の進捗通知とは独立に通知センター / 過去通知画面から確認できる。
  ・送信 payload は visible_params() で「動的フォーム上で見えていた field のみ」を
    通すよう pruning する (互換性のない入力値が実行ロジックに影響しないように)。
  ・実行種別の通常 / 手動 / テスト安全 / テスト本番 / 補償 のいずれの場合でも、
    後方互換のため値が不明であれば "normal" にフォールバックする。

DESIGN NOTE:
  ・旧呼び出し: run_profile_tasks(db, profile, server_id) は維持する。
    scheduler_service.py 側を一切壊さない。
  ・default_server は profile.server_id (サーバー単位画面起源) or ターゲット
    解決後の server_id。
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional

from services.notification_service import NotificationService

from .task_handlers import TaskExecContext, TaskExecResult, run_task
from .task_normalize import (
    mask_task_for_log,
    parse_tasks_field,
    task_summary_for_log,
    validate_task,
    visible_params,
)

logger = logging.getLogger(__name__)


# 実行種別 (run_mode) — 全体で許容する値。未知の値は normal にフォールバック。
RUN_MODES = ("normal", "manual", "test_safe", "test_real", "compensate")


def _normalize_run_mode(value: Any) -> str:
    if isinstance(value, str) and value in RUN_MODES:
        return value
    return "normal"


async def run_profile_tasks(
    db: Any,
    profile: Any,
    server_id: Optional[str],
    *,
    run_mode: str = "normal",
) -> None:
    """profile.tasks を順番に逐次実行する。

    - profile.tasks は新形式 (共通メタ + params) でも旧形式 (フラット) でも可
    - 各タスクは enabled=False ならスキップ
    - 失敗時、continue_on_failure=True なら継続、False ならパイプライン中断
    - retry_count > 0 なら指定回数まで再試行 (retry_interval_seconds の間隔)
    - timeout_seconds > 0 ならハンドラ単位でタイムアウト適用 (task_handlers.run_task)
    """
    run_mode = _normalize_run_mode(run_mode)
    default_server = server_id or profile.server_id
    tasks = parse_tasks_field(profile.tasks, default_server)
    # 各タスクの params を「動的フォーム上で可視だった field のみ」に絞る。
    # 互換性のない旧入力値が実行ロジックに紛れ込まないようにする。
    for t in tasks:
        t["params"] = visible_params(t)

    # enabled かつ task_type を持つものだけが実行対象
    runnable = [t for t in tasks if t.get("enabled", True) and t.get("task_type")]
    total = max(1, len(runnable))

    # 改修⑤: タイトル/本文は i18n キー形式で発行し、UI 側の表示言語に追従させる。
    # (ハードコード英語 "Schedule: ..." / "Starting tasks..." を排除)
    notif = await NotificationService.create(
        db,
        type="schedule",
        title=f"i18n:scheduler.notif_title?profile={profile.name}",
        message="i18n:scheduler.notif_starting",
        server_id=default_server,
        detail=json.dumps(
            {
                "run_mode": run_mode,
                "task_total": total,
                "results": [],
            },
            ensure_ascii=False,
        ),
    )

    all_results: list[dict[str, Any]] = []
    aborted = False
    try:
        for index, task in enumerate(runnable):
            await NotificationService.update(
                db,
                notif.id,
                progress=int((index / total) * 100),
                message=(
                    f"i18n:scheduler.notif_running?task={task_summary_for_log(task)}&current={index + 1}&total={total}"
                ),
            )

            ok, reason = validate_task(task)
            if not ok:
                logger.warning(
                    "Skipping invalid task in profile %s: %s",
                    profile.id,
                    reason,
                )
                all_results.append(
                    {
                        "task": mask_task_for_log(task),
                        "task_type": task.get("task_type") or "",
                        "run_mode": run_mode,
                        "ok": False,
                        "skipped": True,
                        "message": f"invalid:{reason}",
                    }
                )
                if not task.get("continue_on_failure"):
                    aborted = True
                    break
                continue

            result = await _exec_with_retry(
                db=db,
                profile=profile,
                notif_id=notif.id,
                task=task,
                default_server=default_server,
                run_mode=run_mode,
            )
            all_results.append(
                {
                    "task": mask_task_for_log(task),
                    "task_type": task.get("task_type") or "",
                    "run_mode": run_mode,
                    "ok": result.ok,
                    "skipped": result.skipped,
                    "message": result.message,
                    # detail は秘匿が混ざる可能性があるので、ハンドラ側で十分マスク済み
                    # 前提だが、ここでは念のため明示マスキング対象キーを潰す
                    "detail": _mask_result_detail(task, result.detail or {}),
                }
            )
            if (not result.ok) and (not task.get("continue_on_failure")):
                aborted = True
                logger.info(
                    "Task pipeline aborted at index=%d task_type=%s message=%s",
                    index,
                    task.get("task_type"),
                    result.message,
                )
                break

        status = "failed" if aborted else "success"
        progress = int(((len(all_results)) / total) * 100) if aborted else 100
        await NotificationService.update(
            db,
            notif.id,
            progress=progress,
            status=status,
            message=(
                "i18n:scheduler.notif_completed"
                if status == "success"
                else (f"i18n:scheduler.notif_aborted?completed={len(all_results)}&total={total}")
            ),
            detail=json.dumps(
                {
                    "run_mode": run_mode,
                    "task_total": total,
                    "results": all_results,
                },
                ensure_ascii=False,
            ),
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Schedule execution failed: %s", exc)
        await NotificationService.update(
            db,
            notif.id,
            status="failed",
            message=str(exc),
            detail=json.dumps(
                {
                    "run_mode": run_mode,
                    "task_total": total,
                    "results": all_results,
                    "error": str(exc),
                },
                ensure_ascii=False,
            ),
        )


async def _exec_with_retry(
    db: Any,
    profile: Any,
    notif_id: str,
    task: dict[str, Any],
    default_server: Optional[str],
    run_mode: str,
) -> TaskExecResult:
    """単一タスクを retry_count に従って再試行付きで実行する。"""
    retries = max(0, int(task.get("retry_count") or 0))
    interval = max(0, int(task.get("retry_interval_seconds") or 0))
    attempt = 0
    last_result: TaskExecResult = TaskExecResult(ok=False, message="never_executed")
    while True:
        ctx = TaskExecContext(
            db=db,
            profile=profile,
            notif_id=notif_id,
            task=task,
            default_server=default_server,
            run_mode=run_mode,
        )
        try:
            last_result = await run_task(ctx)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Task handler raised: %s", exc)
            last_result = TaskExecResult(ok=False, message=f"exception:{exc}")
        if last_result.ok or attempt >= retries:
            return last_result
        attempt += 1
        if interval > 0:
            await asyncio.sleep(interval)


# 秘匿値が混ざりやすい代表的なキー名 (ハンドラ側で詰めた detail に対する最終ガード)
_DETAIL_SECRET_KEYS = {
    "token",
    "secret",
    "password",
    "authorization",
    "bearer",
    "api_key",
    "apikey",
    "credential",
    "cookie",
}
_MASK = "********"


def _mask_result_detail(task: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
    """ハンドラから返ってきた detail に対する最終ガード。

    キー名ベースのマスキング + headers 内ヘッダーマスキング +
    [修正] URL 値中の Discord Webhook や sensitive query も取り除く。
    """
    from .task_normalize import _DISCORD_WEBHOOK_URL_RE, is_sensitive_key  # 遅延 import

    out: dict[str, Any] = {}
    for key, value in (detail or {}).items():
        lk = str(key).lower()
        if any(s in lk for s in _DETAIL_SECRET_KEYS):
            out[key] = _MASK
            continue
        # headers 系は dict / list 形式どちらでも値だけマスク
        if lk in ("request_headers", "response_headers", "headers"):
            if isinstance(value, dict):
                out[key] = {k: (_MASK if v and is_sensitive_key(k) else v) for k, v in value.items()}
                continue
            if isinstance(value, list):
                masked: list[Any] = []
                for item in value:
                    if isinstance(item, dict):
                        name = item.get("name") or item.get("key") or ""
                        v = item.get("value")
                        if v and is_sensitive_key(name):
                            v = _MASK
                        masked.append({"name": name, "value": v})
                    else:
                        masked.append(item)
                out[key] = masked
                continue
        # [修正] URL 値: Discord Webhook URL は全体伏字、
        # それ以外は ?token=xxx 系を伏字化
        if lk == "url" and isinstance(value, str):
            if value and _DISCORD_WEBHOOK_URL_RE.search(value):
                out[key] = _MASK
                continue
            if value and "?" in value:
                try:
                    base, qs = value.split("?", 1)
                    pairs: list[str] = []
                    for pair in qs.split("&"):
                        if "=" in pair:
                            k2, v2 = pair.split("=", 1)
                            if v2 and is_sensitive_key(k2):
                                v2 = _MASK
                            pairs.append(f"{k2}={v2}")
                        else:
                            pairs.append(pair)
                    out[key] = base + ("?" + "&".join(pairs) if pairs else "")
                    continue
                except Exception:  # noqa: BLE001
                    pass
        out[key] = value
    return out

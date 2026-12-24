# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task execution pipeline executing sequential tasks with retries, timeouts, and logging.
JA: 再試行、タイムアウト、およびログ記録を制御しながらタスク配列を逐次実行するオートメーションパイプライン。
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional

from core.i18n_helper import _i18n_param

from services.notification_service import NotificationService, notified_members

# EN: Importing these modules registers their handlers in task_handlers._REGISTRY.
# JA: 各モジュールの import により、ハンドラが task_handlers._REGISTRY へ登録される。
from . import (
    task_handler_automation,  # noqa: F401
    task_handler_discord,  # noqa: F401
    task_handler_io,  # noqa: F401
    task_handler_wait,  # noqa: F401
    task_handler_world,  # noqa: F401
)
from .task_handlers import TaskExecContext, TaskExecResult, run_task
from .task_normalize import (
    WORLD_RESET_TASK,
    mask_task_for_log,
    parse_tasks_field,
    task_summary_for_log,
    validate_task,
    visible_params,
)

logger = logging.getLogger(__name__)


# 実行種別 (run_mode) — 全体で許容する値。未知の値は normal にフォールバック。
RUN_MODES = ("normal", "manual", "test_safe")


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
    trigger_meta: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    EN: Sequentially execute profile tasks respecting execution control flags and recording step results.
    JA: 実行制御フラグを尊重しステップごとの結果を記録しながらプロファイルタスクを逐次実行する。
    """
    run_mode = _normalize_run_mode(run_mode)
    is_dry_run = run_mode == "test_safe"
    default_server = server_id or profile.server_id
    tasks = parse_tasks_field(profile.tasks, default_server)
    # 各タスクの params を「動的フォーム上で可視だった field のみ」に絞る。
    # 互換性のない旧入力値が実行ロジックに紛れ込まないようにする。
    for t in tasks:
        t["params"] = visible_params(t)

    # enabled かつ task_type を持つものだけが実行対象
    runnable = [t for t in tasks if t.get("enabled", True) and t.get("task_type")]
    if (trigger_meta or {}).get("missed"):
        # EN: Catching up on a missed schedule only makes a reservation; announcements and other steps are stale.
        # JA: 取りこぼした予定では予約だけを行う。告知などの他のアクションは時機を逸しているため実行しない。
        runnable = [t for t in runnable if t["task_type"] == WORLD_RESET_TASK]
    total = max(1, len(runnable))

    # EN: Suppress notifications during safe test runs so they leave no operational trace.
    # JA: 安全テスト時は通知を作成せず、本番の通知履歴に影響を与えない。
    notif = None
    if not is_dry_run:
        notif = await NotificationService.create(
            db,
            type="automation",
            visibility=profile.notification_center_mode,
            title=f"i18n:automation.notif_title?profile={_i18n_param(profile.name)}",
            message="i18n:automation.notif_starting",
            server_id=default_server,
            member_ids=await notified_members(db, profile),
            detail=json.dumps(
                {
                    "run_mode": run_mode,
                    "task_total": total,
                    "results": [],
                },
                ensure_ascii=False,
            ),
        )
    notif_id = notif.id if notif is not None else ""

    all_results: list[dict[str, Any]] = []
    aborted = False
    resolved_trigger_meta = {"trigger_reason": run_mode, **(trigger_meta or {})}
    shared_vars: dict[str, Any] = {}
    try:
        for index, task in enumerate(runnable):
            if notif is not None:
                await NotificationService.update(
                    db,
                    notif_id,
                    progress=int((index / total) * 100),
                    message=(
                        f"i18n:automation.notif_running?task={task_summary_for_log(task)}&current={index + 1}&total={total}"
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
                notif_id=notif_id,
                task=task,
                default_server=default_server,
                run_mode=run_mode,
                trigger_meta=resolved_trigger_meta,
                shared_vars=shared_vars,
            )
            if result.ok and task.get("task_type") == "backup_run_profile" and isinstance(result.detail, dict):
                if result.detail.get("filename"):
                    shared_vars["backup_filename"] = str(result.detail["filename"])
                if result.detail.get("size"):
                    shared_vars["backup_size"] = str(result.detail["size"])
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
        ok_count = sum(1 for item in all_results if item.get("ok"))
        first_error = next(
            (str(item.get("message") or "") for item in all_results if not item.get("ok") and item.get("message")),
            "",
        )
        summary_text = f"{ok_count}/{len(all_results)} ({first_error})" if first_error else f"{ok_count}/{len(all_results)}"
        if notif is not None:
            await NotificationService.update(
                db,
                notif_id,
                progress=progress,
                status=status,
                message=(
                    "i18n:automation.notif_completed"
                    if status == "success"
                    else (f"i18n:automation.notif_aborted?completed={len(all_results)}&total={total}")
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
        return {
            "status": status,
            "task_total": total,
            "results": all_results,
            "summary": summary_text,
            "error_message": first_error,
        }
    except asyncio.CancelledError:
        # EN: Close the notification on cancellation; otherwise it would stay "running" forever.
        # JA: 中断時に通知を閉じる。閉じないと「実行中」のまま残り続ける。
        if notif is not None:
            await NotificationService.update(
                None, notif_id, status="cancelled", message="i18n:automation.notif_cancelled"
            )
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error("Automation execution failed: %s", str(exc))
        if notif is not None:
            await NotificationService.update(
                db,
                notif_id,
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
        return {
            "status": "failed",
            "task_total": total,
            "results": all_results,
            "summary": str(exc),
            "error_message": str(exc),
        }


async def _exec_with_retry(
    db: Any,
    profile: Any,
    notif_id: str,
    task: dict[str, Any],
    default_server: Optional[str],
    run_mode: str,
    *,
    trigger_meta: Optional[dict[str, Any]] = None,
    shared_vars: Optional[dict[str, Any]] = None,
) -> TaskExecResult:
    """
    EN: Execute a single task dispatch with configured retry count and exponential backoff delay.
    JA: 設定された再試行回数およびバックオフ待機を適用して単一タスクの実行をディスパッチする。
    """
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
            trigger_meta=dict(trigger_meta or {}),
            shared_vars=dict(shared_vars or {}),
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
    """
    EN: Final masking guard on detail dictionaries returned by task handlers, sanitizing secrets and webhook URLs.
    JA: タスクハンドラが返却した detail に対する機密情報・ヘッダー・Discord Webhook URL等のマスキングガード。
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
        #  URL 値: Discord Webhook URL は全体伏字、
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

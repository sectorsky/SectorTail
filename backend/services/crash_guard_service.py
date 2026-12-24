# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Crash guard service recording crashes and blocking unattended starts of servers that keep crashing.
JA: クラッシュを記録し、クラッシュを繰り返すサーバーの無人起動を遮断するクラッシュガードサービス。

EN: States: "closed" allows every start, "open" blocks unattended starts, and "half_open" is a manual start
    that has not proven stable yet. A crash in "half_open" reopens the guard without further retries.
JA: 状態: closed はすべての起動を許可し、open は無人起動を遮断する。half_open は手動起動後にまだ安定が
    確認できていない状態で、この間のクラッシュは再試行せず直ちに open へ戻す。
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import database
from core.i18n_helper import _i18n_param
from core.logging import get_logger
from models import MinecraftServer, ServerCrashRecord
from sqlalchemy import delete, func, select, update

from services import audit_service
from services.crash_analysis_service import CrashAnalysis, analyze_server_crash
from services.i18n_helper import translate
from services.notification_service import NotificationService

logger = get_logger("app.crash_guard")

STATE_CLOSED = "closed"
STATE_HALF_OPEN = "half_open"
STATE_OPEN = "open"

REASON_WINDOW_LIMIT = "window_limit"
REASON_CONSECUTIVE_LIMIT = "consecutive_limit"
REASON_UNRECOVERABLE = "unrecoverable"
REASON_RECURRED = "recurred"
REASON_RESTART_FAILED = "restart_failed"

# EN: Counting over a window catches servers that run past the stability timer before every crash.
# JA: 一定期間で数えることで、安定判定の時間を過ぎてから毎回クラッシュするサーバーも検知する。
CRASH_WINDOW_MINUTES = 30
CRASH_HISTORY_LIMIT = 50
DEFAULT_MAX_RESTARTS = 3
_ANALYSIS_TIMEOUT_SECONDS = 30.0

# EN: Result code translated by the automation history (automation.task_error.*).
# JA: オートメーションの実行履歴で翻訳される結果コード (automation.task_error.*)。
RESULT_BLOCKED = "crash_guard_open"

_RE_MARKDOWN = re.compile(r"([\\`*_~|<>\[\]()#])")


@dataclass
class CrashOutcome:
    """
    EN: Decision returned to the process manager after a crash has been analyzed and recorded.
    JA: クラッシュの解析と記録を終えた後、プロセス管理側へ返す判断結果。
    """

    blocked: bool = False
    reason: str = ""
    analysis: CrashAnalysis = field(default_factory=CrashAnalysis)


def _label(server: MinecraftServer) -> str:
    return (server.display_name or server.name or str(server.id)).strip()


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _max_restarts(server: MinecraftServer) -> int:
    return int(server.max_crash_restarts or DEFAULT_MAX_RESTARTS)


async def _count_recent(db: Any, server: MinecraftServer, now: datetime) -> int:
    """
    EN: Count crashes inside the window, ignoring those that happened before the last manual start or reset.
    JA: 期間内のクラッシュ数を数える。最後の手動起動または解除より前のものは含めない。
    """
    since = now - timedelta(minutes=CRASH_WINDOW_MINUTES)
    reset_at = _as_utc(server.crash_guard_reset_at)
    if reset_at is not None and reset_at > since:
        since = reset_at
    stmt = select(func.count(ServerCrashRecord.id)).where(
        ServerCrashRecord.server_id == server.id, ServerCrashRecord.occurred_at >= since
    )
    return int((await db.execute(stmt)).scalar_one() or 0)


async def _prune_history(db: Any, server_id: str) -> None:
    keep = (
        select(ServerCrashRecord.id)
        .where(ServerCrashRecord.server_id == server_id)
        .order_by(ServerCrashRecord.occurred_at.desc(), ServerCrashRecord.id.desc())
        .limit(CRASH_HISTORY_LIMIT)
    )
    await db.execute(
        delete(ServerCrashRecord)
        .where(ServerCrashRecord.server_id == server_id, ServerCrashRecord.id.not_in(keep))
        .execution_options(synchronize_session=False)
    )


async def _notify(db: Any, server: MinecraftServer, title: str, message: str, detail: dict[str, Any]) -> None:
    await NotificationService.create(
        db,
        type="server_crash",
        title=title,
        message=message,
        detail=json.dumps(
            {"server_id": server.id, "server_name": _label(server), **detail},
            ensure_ascii=False,
        ),
        server_id=server.id,
        status="failed",
        progress=100,
    )


def _analysis_detail(analysis: Optional[CrashAnalysis]) -> dict[str, Any]:
    if analysis is None:
        return {}
    return {"category": analysis.category, "suspects": [item.name for item in analysis.suspects]}


async def _open_guard(
    db: Any,
    server: MinecraftServer,
    reason: str,
    *,
    crash_count: int,
    max_restarts: int,
    analysis: Optional[CrashAnalysis] = None,
) -> None:
    """
    EN: Switch the guard to open and leave one notification and one audit entry in the caller's transaction.
    JA: ガードを open へ切り替え、呼び出し元のトランザクション内で通知と監査ログを 1 件ずつ記録する。
    """
    server.crash_guard_state = STATE_OPEN
    server.crash_guard_reason = reason
    server.crash_guard_tripped_at = datetime.now(timezone.utc)
    label = _i18n_param(_label(server))
    messages = {
        REASON_WINDOW_LIMIT: (
            f"i18n:notifications.crash_guard_window_limit?server={label}&count={crash_count}&minutes={CRASH_WINDOW_MINUTES}"
        ),
        REASON_CONSECUTIVE_LIMIT: f"i18n:notifications.crash_limit_reached_body?server={label}&max={max_restarts}",
        REASON_UNRECOVERABLE: f"i18n:notifications.crash_guard_unrecoverable?server={label}",
        REASON_RECURRED: f"i18n:notifications.crash_guard_recurred?server={label}",
        REASON_RESTART_FAILED: f"i18n:notifications.crash_guard_restart_failed?server={label}",
    }
    logger.error("Crash guard opened for server %s (reason=%s, crashes=%d)", server.id, reason, crash_count)
    await _notify(
        db,
        server,
        f"i18n:notifications.crash_guard_title?server={label}",
        messages[reason],
        {"reason": reason, "max_restarts": max_restarts, **_analysis_detail(analysis)},
    )
    audit_service.record(
        db,
        action=audit_service.AuditAction.SERVER_CRASH_GUARD_OPEN,
        target=f"server:{server.id}",
        detail={"reason": reason, "crash_count": crash_count, "max_restarts": max_restarts},
        server_id=server.id,
    )


def _publish_crashed(server: MinecraftServer) -> None:
    try:
        from services.event_bus import event_bus

        event_bus.publish_sync(
            "server_status",
            "server.status_changed",
            server_id=str(server.id),
            payload={"status": "crashed", "name": server.name},
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Crash status publish skipped for %s: %s", server.id, str(exc))


async def _analyze(
    server: MinecraftServer, console_lines: list[str], started_at: Optional[datetime], exit_code: Optional[int]
) -> CrashAnalysis:
    """
    EN: Run the blocking analysis in a thread; a failure degrades to an unknown cause instead of stopping recovery.
    JA: ブロッキング処理となる解析をスレッドで実行する。失敗時は原因不明として扱い、復旧処理は継続する。
    """
    # EN: Some filesystems store modification times with a two-second resolution.
    # JA: 更新日時を 2 秒単位で保存するファイルシステムがあるため、その分の余裕を持たせる。
    since = (_as_utc(started_at) or datetime.now(timezone.utc)).timestamp() - 2
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(
                analyze_server_crash,
                server,
                console_lines=console_lines,
                since_timestamp=since,
                exit_code=exit_code,
            ),
            timeout=_ANALYSIS_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Crash analysis failed for server %s: %s", server.id, str(exc) or type(exc).__name__)
        return CrashAnalysis()


async def register_crash(
    server_id: str,
    *,
    console_lines: list[str],
    started_at: Optional[datetime],
    exit_code: Optional[int],
) -> CrashOutcome:
    """
    EN: Analyze and record one crash, then decide whether unattended starts must stop. Errors never propagate.
    JA: 1 件のクラッシュを解析・記録し、無人起動を止めるべきかを判断する。例外は呼び出し元へ伝播させない。
    """
    outcome = CrashOutcome()
    try:
        now = datetime.now(timezone.utc)
        async with database.AsyncSessionLocal() as db:
            server = await db.get(MinecraftServer, server_id)
        if server is None:
            return outcome
        outcome.analysis = analysis = await _analyze(server, console_lines, started_at, exit_code)

        async with database.AsyncSessionLocal() as db:
            # EN: Reload because settings or the guard may have changed while the analysis was running.
            # JA: 解析中に設定やガードの状態が変わっている可能性があるため読み直す。
            server = await db.get(MinecraftServer, server_id)
            if server is None:
                return outcome
            began = _as_utc(started_at)
            record = ServerCrashRecord(
                server_id=server_id,
                occurred_at=now,
                exit_code=exit_code,
                uptime_seconds=max(0, int((now - began).total_seconds())) if began else None,
                category=analysis.category,
                analysis_json=json.dumps(analysis.to_dict(), ensure_ascii=False),
            )
            db.add(record)
            await db.flush()

            count = await _count_recent(db, server, now)
            maximum = _max_restarts(server)
            if server.crash_guard_state in (STATE_OPEN, STATE_HALF_OPEN):
                outcome.reason = REASON_RECURRED
            elif analysis.restart_futile:
                outcome.reason = REASON_UNRECOVERABLE
            elif count > maximum:
                outcome.reason = REASON_WINDOW_LIMIT
            outcome.blocked = bool(outcome.reason)

            if outcome.blocked:
                record.guard_reason = outcome.reason
                await _open_guard(
                    db, server, outcome.reason, crash_count=count, max_restarts=maximum, analysis=analysis
                )
            elif count <= 1:
                label = _i18n_param(_label(server))
                await _notify(
                    db,
                    server,
                    f"i18n:notifications.crash_detected_title?server={label}",
                    f"i18n:notifications.crash_detected_body?server={label}",
                    {"reason": "crash_detected", **_analysis_detail(analysis)},
                )
            await _prune_history(db, server_id)
            await db.commit()
        _publish_crashed(server)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Crash of server %s could not be recorded: %s", server_id, str(exc))
    return outcome


async def trip(server_id: str, reason: str, *, crash_count: int, max_restarts: int) -> None:
    """
    EN: Open the guard when the process manager itself gives up restarting a server.
    JA: プロセス管理側が再起動を断念した場合にガードを open へ切り替える。
    """
    try:
        async with database.AsyncSessionLocal() as db:
            server = await db.get(MinecraftServer, server_id)
            if server is None:
                return
            await _open_guard(db, server, reason, crash_count=crash_count, max_restarts=max_restarts)
            await db.commit()
        _publish_crashed(server)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Crash guard could not be opened for server %s: %s", server_id, str(exc))


async def mark_stable(server_id: str) -> None:
    """
    EN: Close the guard once a manually started server has stayed up for the stability period.
    JA: 手動起動したサーバーが安定判定の時間を超えて稼働した時点でガードを closed へ戻す。
    """
    try:
        async with database.AsyncSessionLocal() as db:
            await db.execute(
                update(MinecraftServer)
                .where(MinecraftServer.id == server_id, MinecraftServer.crash_guard_state == STATE_HALF_OPEN)
                .values(crash_guard_state=STATE_CLOSED, crash_guard_reason="", crash_guard_tripped_at=None)
            )
            await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Crash guard stability update skipped for %s: %s", server_id, str(exc))


async def is_blocked(db: Any, server_id: str) -> bool:
    """
    EN: Return whether unattended starts of the server are currently blocked.
    JA: 対象サーバーの無人起動が現在遮断されているかを返す。
    """
    stmt = select(MinecraftServer.crash_guard_state).where(MinecraftServer.id == server_id)
    return (await db.execute(stmt)).scalar_one_or_none() == STATE_OPEN


async def blocks_unattended_start(server_id: str) -> bool:
    """
    EN: Session-free variant of is_blocked() for background jobs. A failed lookup never blocks a start.
    JA: DB セッションを持たないバックグラウンド処理向けの is_blocked()。照会に失敗した場合は起動を妨げない。
    """
    try:
        async with database.AsyncSessionLocal() as db:
            return await is_blocked(db, server_id)
    except Exception as exc:  # noqa: BLE001
        logger.debug("Crash guard lookup skipped for %s: %s", server_id, str(exc))
        return False


async def begin_manual_start(db: Any, server: MinecraftServer) -> bool:
    """
    EN: Start a new observation period for a person's launch. Commit before spawning so that an instant crash
        is judged against the updated state. Returns whether the guard was open.
    JA: 人による起動を起点に観察期間を始める。直後のクラッシュが更新後の状態で判定されるよう、プロセス生成前に
        コミットする。戻り値はガードが open だったかを表す。
    """
    # EN: The crash handler writes through its own session, so the loaded value may be stale.
    # JA: クラッシュ処理は別のセッションで書き込むため、読み込み済みの値が古い可能性がある。
    await db.refresh(server, ["crash_guard_state"])
    was_open = server.crash_guard_state == STATE_OPEN
    if was_open:
        server.crash_guard_state = STATE_HALF_OPEN
    server.crash_guard_reset_at = datetime.now(timezone.utc)
    await db.commit()
    return was_open


async def cancel_manual_start(db: Any, server: MinecraftServer, was_open: bool) -> None:
    """
    EN: Restore the open state when the launch failed before any process was created.
    JA: プロセスを生成できずに起動が失敗した場合、open 状態へ戻す。
    """
    if was_open:
        server.crash_guard_state = STATE_OPEN
        await db.commit()


async def reset(db: Any, server: MinecraftServer, actor: Any) -> None:
    """
    EN: Close the guard without starting the server and forget earlier crashes for future decisions.
    JA: サーバーを起動せずにガードを closed へ戻し、それまでのクラッシュを以後の判定から除外する。
    """
    previous = server.crash_guard_reason
    server.crash_guard_state = STATE_CLOSED
    server.crash_guard_reason = ""
    server.crash_guard_tripped_at = None
    server.crash_guard_reset_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        action=audit_service.AuditAction.SERVER_CRASH_GUARD_RESET,
        actor=actor,
        target=f"server:{server.id}",
        detail={"previous_reason": previous},
        server_id=server.id,
    )
    await db.commit()


async def get_overview(db: Any, server: MinecraftServer, limit: int = 10) -> dict[str, Any]:
    """
    EN: Build the crash history and guard state shown on the server page.
    JA: サーバー画面に表示するクラッシュ履歴とガード状態を組み立てる。
    """
    rows = (
        (
            await db.execute(
                select(ServerCrashRecord)
                .where(ServerCrashRecord.server_id == server.id)
                .order_by(ServerCrashRecord.occurred_at.desc(), ServerCrashRecord.id.desc())
                .limit(max(1, min(int(limit), CRASH_HISTORY_LIMIT)))
            )
        )
        .scalars()
        .all()
    )
    tripped_at = _as_utc(server.crash_guard_tripped_at)
    items: list[dict[str, Any]] = []
    for row in rows:
        try:
            analysis = json.loads(row.analysis_json or "{}")
        except (TypeError, ValueError):
            analysis = {}
        occurred_at = _as_utc(row.occurred_at)
        items.append(
            {
                **CrashAnalysis().to_dict(),
                **(analysis if isinstance(analysis, dict) else {}),
                "id": row.id,
                "occurred_at": occurred_at.isoformat() if occurred_at else None,
                "exit_code": row.exit_code,
                "uptime_seconds": row.uptime_seconds,
                "guard_reason": row.guard_reason,
            }
        )
    return {
        "guard": {
            "state": server.crash_guard_state or STATE_CLOSED,
            "reason": server.crash_guard_reason or "",
            "tripped_at": tripped_at.isoformat() if tripped_at else None,
            "window_minutes": CRASH_WINDOW_MINUTES,
            "max_restarts": _max_restarts(server),
        },
        "items": items,
    }


async def build_discord_detail(outcome: CrashOutcome, exit_code: Optional[int]) -> str:
    """
    EN: Summarize a crash for Discord in the configured language, without paths or stack traces.
    JA: 設定言語でクラッシュの要約を作成する。パスやスタックトレースは含めない。
    """
    from services.discord_placeholder_service import _load_app_locale_settings

    _, lang = await _load_app_locale_settings()
    analysis = outcome.analysis
    parts = [
        translate("crash.discord.cause", lang, cause=translate(f"crash.category.{analysis.category}", lang)),
    ]
    if analysis.suspects:
        # EN: Names come from third-party JAR metadata, so neutralize Markdown and mentions.
        # JA: 名称は第三者の JAR に由来するため、Markdown とメンションを無効化する。
        names = ", ".join(
            _RE_MARKDOWN.sub(r"\\\1", item.name).replace("@", "@\u200b") for item in analysis.suspects
        )
        parts.append(translate("crash.discord.suspects", lang, names=names))
    if exit_code is not None:
        parts.append(translate("crash.discord.exit_code", lang, code=exit_code))
    if outcome.blocked:
        parts.append(translate("crash.discord.guarded", lang))
    return "\n".join(parts)

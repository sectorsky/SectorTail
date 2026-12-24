# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Play time since an automation last succeeded, used by the player.played_minutes condition. It is counted from the
    stored player-count samples, so it survives a restart and a failed run stays due until one succeeds.
JA: 条件 player.played_minutes で使う、オートメーションの前回成功以降に遊ばれた時間。保存済みの人数の記録から
    数えるため、再起動しても失われず、失敗した実行は成功するまで対象に残り続ける。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Iterable

from sqlalchemy import case, func, select

from .models import iter_leaves

PLAYED_MINUTES = ("player", "played_minutes")
_SECONDS_PER_DAY = 86400
_MIN_BREAK_SECONDS = 60


def play_time_server_ids(node: Any, default_server_id: str) -> set[str]:
    """
    EN: Servers whose play time the condition tree needs; empty when the condition is not used.
    JA: 条件ツリーが遊ばれた時間を必要とするサーバー。この条件を使っていなければ空集合を返す。
    """
    leaves = (leaf for leaf in iter_leaves(node) if (leaf.category, leaf.kind) == PLAYED_MINUTES)
    return {sid for sid in (leaf.target_server_id or default_server_id for leaf in leaves) if sid}


async def last_success_at(db: Any, automation_id: str) -> datetime | None:
    """
    EN: Start time of the latest successful run. The start is used because play during the run is not covered by it.
    JA: 直近に成功した実行の開始時刻。実行中に遊ばれた分はその実行に含まれないため、終了時刻ではなく開始時刻を使う。
    """
    from models import AutomationExecutionLog

    return await db.scalar(
        select(func.max(AutomationExecutionLog.started_at)).where(
            AutomationExecutionLog.profile_id == automation_id, AutomationExecutionLog.status == "success"
        )
    )


async def played_minutes(db: Any, server_id: str, since: datetime | None) -> float:
    """
    EN: Minutes during which at least one player was online after `since`. Each sample stands for the time since the
        previous one, so the result does not depend on the sampling interval. A long gap means nothing was recorded,
        for example while SectorTail was off, and counts as a single interval.
    JA: `since` 以降に 1 人以上が参加していた分数。各記録が直前の記録からの時間を表すとみなすため、記録間隔の設定に
        左右されない。SectorTail の停止中など、記録が途切れた長い空白は 1 回分の間隔として数える。
    """
    from models import ServerMetric

    from services.app_settings_helper import get_app_setting_int

    interval = max(1, await get_app_setting_int("metrics_interval_seconds", 10, db=db))
    previous = func.lag(ServerMetric.sampled_at).over(order_by=ServerMetric.sampled_at)
    samples = select(
        ServerMetric.player_count,
        ((func.julianday(ServerMetric.sampled_at) - func.julianday(previous)) * _SECONDS_PER_DAY).label("gap"),
    ).where(ServerMetric.server_id == server_id)
    if since is not None:
        samples = samples.where(ServerMetric.sampled_at >= since)
    sample = samples.subquery()
    longest_gap = max(_MIN_BREAK_SECONDS, interval * 2)
    seconds = case((sample.c.gap <= longest_gap, sample.c.gap), else_=interval)
    total = await db.scalar(select(func.sum(seconds)).where(sample.c.player_count > 0))
    return round(float(total or 0) / 60, 1)


async def load_play_time(db: Any, automation: Any, server_ids: Iterable[str]) -> dict[str, float]:
    """
    EN: Play time per server since the automation last succeeded, or since it was created when it never has.
    JA: オートメーションの前回成功以降、成功したことがなければ作成以降の、サーバーごとの遊ばれた時間。
    """
    wanted = sorted(set(server_ids))
    if not wanted:
        return {}
    since = await last_success_at(db, automation.id) or automation.created_at
    return {server_id: await played_minutes(db, server_id, since) for server_id in wanted}

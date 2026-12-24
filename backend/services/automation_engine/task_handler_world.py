# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Automation task handler that resets a world on schedule or reserves the reset for the next launch.
JA: 定時にワールドをリセットするか、次の起動時のリセットを予約するタスクハンドラ。
"""

from __future__ import annotations

import logging

from .task_handlers import TaskExecContext, TaskExecResult, register
from .task_normalize import WORLD_RESET_TASK

logger = logging.getLogger(__name__)


@register(WORLD_RESET_TASK)
async def _h_world_reset(ctx: TaskExecContext) -> TaskExecResult:
    from models import MinecraftServer

    from services.world_reset import service
    from services.world_reset.errors import WorldResetError
    from services.world_reset.options import TIMING_NEXT_START, parse_options

    server = await ctx.db.get(MinecraftServer, ctx.server_id) if ctx.server_id else None
    if server is None:
        return TaskExecResult(ok=False, message="server_not_found")
    manual = ctx.run_mode == "manual"
    automation = service.AutomationRef(
        id=getattr(ctx.profile, "id", None), name=str(getattr(ctx.profile, "name", "") or "")
    )
    try:
        options = parse_options(ctx.params, server.server_type)
        if options.timing == TIMING_NEXT_START:
            outcome = await service.reserve(server, options, automation, manual=manual)
        elif ctx.trigger_meta.get("missed"):
            await service.report_missed(server, automation)
            return TaskExecResult(ok=True, skipped=True, message="world_reset_missed")
        else:
            outcome = await service.run_scheduled(server, options, automation, manual=manual)
    except WorldResetError as exc:
        logger.warning("World reset of server %s was not started: %s", server.id, exc.code)
        await service.report_rejected(server, exc)
        return TaskExecResult(ok=False, message=f"world_reset_{exc.code}")
    return TaskExecResult(ok=outcome.ok, skipped=outcome.skipped, message=outcome.message, detail=outcome.detail)

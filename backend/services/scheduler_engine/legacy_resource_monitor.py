"""
旧 trigger_type=resource プロファイルの監視ループ。

新スケジューラエンジンでは host.cpu_percent / host.ram_percent を
condition で表現できるため、新規ユーザーは利用しない想定。
ただし旧データの互換のため、本モジュールが旧形式プロファイルを
ポーリングして発火を続ける。

scheduler_service.py を 300 行程度に保つために分離した。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from .runtime_resolver import build_runtime_state
from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)


async def monitor_legacy_resource_profiles(
    is_running: Callable[[], bool],
    tracker: SchedulerStateTracker,
    execute_profile: Callable[[str], Awaitable[None]],
) -> None:
    """旧 resource プロファイルだけを 10 秒間隔でチェックする無限ループ。"""
    while is_running():
        try:
            from database import AsyncSessionLocal
            from models import SchedulerProfile
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(SchedulerProfile).where(SchedulerProfile.is_enabled == True)  # noqa: E712
                )
                profiles = result.scalars().all()
                for profile in profiles:
                    if profile.trigger_type == "resource":
                        await _check_legacy_resource(profile, tracker, execute_profile)
        except Exception as exc:  # noqa: BLE001
            logger.error("Resource monitor error: %s", exc)
        await asyncio.sleep(10)


async def _check_legacy_resource(
    profile: Any,
    tracker: SchedulerStateTracker,
    execute_profile: Callable[[str], Awaitable[None]],
) -> None:
    try:
        cfg = json.loads(profile.trigger_config or "{}")
    except Exception:
        return
    target_server = profile.server_id or cfg.get("target_server")
    if not target_server:
        return
    runtime = build_runtime_state(target_server)
    metrics = runtime.get("metrics") or {}
    cpu = metrics.get("mc_cpu_percent", 0)
    ram = metrics.get("mc_memory_mb", 0)
    threshold = cfg.get("threshold", 100)
    condition_met = (
        (cfg.get("metric") == "cpu" and cpu >= threshold)
        or (cfg.get("metric") == "ram" and ram >= threshold)
    )
    if not condition_met:
        return
    if tracker.cooldown_active(profile.id, 300):
        return
    asyncio.create_task(execute_profile(profile.id))

"""
EN: Monitor and evaluation loop for resource-driven and conditional manual scheduler profiles.
JA: リソース駆動型および条件付き手動スケジューラプロファイルを監視・評価するバックグラウンドループ。
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from .condition_eval import evaluate_conditions
from .normalize import normalize_profile_config
from .runtime_resolver import build_runtime_state
from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)

# 条件評価のポーリング間隔 (秒)。
_MONITOR_INTERVAL_SECONDS = 10

# manual プロファイルの最小再発火間隔 (秒)。
# 条件が成立し続ける場合に毎周回発火し続けるのを防ぐ下限。
_MANUAL_MIN_COOLDOWN_SECONDS = 60


async def monitor_legacy_resource_profiles(
    is_running: Callable[[], bool],
    tracker: SchedulerStateTracker,
    execute_profile: Callable[[str], Awaitable[None]],
) -> None:
    """
    EN: Background loop evaluating resource profiles and condition-driven manual profiles.
    JA: リソースプロファイルおよび条件駆動手動プロファイルを定期評価するバックグラウンドループ。
    """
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
                        # 旧形式 (後方互換)
                        await _check_legacy_resource(profile, tracker, execute_profile)
                    elif profile.trigger_type == "composite":
                        #  新形式の条件駆動 (manual) プロファイル
                        await _check_manual_condition_profile(profile, tracker, execute_profile)
        except Exception as exc:  # noqa: BLE001
            logger.error("Resource/condition monitor error: %s", exc)
        await asyncio.sleep(_MONITOR_INTERVAL_SECONDS)


async def _check_legacy_resource(
    profile: Any,
    tracker: SchedulerStateTracker,
    execute_profile: Callable[[str], Awaitable[None]],
) -> None:
    try:
        cfg = json.loads(profile.trigger_config or "{}")
    except Exception:  # noqa: BLE001
        return
    target_server = profile.server_id or cfg.get("target_server")
    if not target_server:
        return
    runtime = build_runtime_state(target_server)
    metrics = runtime.get("metrics") or {}
    cpu = metrics.get("mc_cpu_percent", 0)
    ram = metrics.get("mc_memory_mb", 0)
    threshold = cfg.get("threshold", 100)
    condition_met = (cfg.get("metric") == "cpu" and cpu >= threshold) or (
        cfg.get("metric") == "ram" and ram >= threshold
    )
    if not condition_met:
        return
    if tracker.cooldown_active(profile.id, 300):
        return
    asyncio.create_task(execute_profile(profile.id))


def _manual_target_server_ids(profile: Any, normalized: Any) -> list[str]:
    """
    EN: Return list of target server IDs for conditional profile evaluation (empty indicates global).
    JA: 条件評価の対象となるサーバーID一覧を返す（空はグローバル対象を示す）。
    """
    ids: list[str] = []
    if profile.server_id:
        ids.append(profile.server_id)
    for sid in getattr(normalized.targets, "server_ids", []) or []:
        if sid and sid not in ids:
            ids.append(sid)
    # 対象指定が無いプロファイルはグローバル (server_id 空) として 1 回評価する
    return ids or [""]


def _manual_cooldown_seconds(profile: Any, normalized: Any) -> int:
    """
    EN: Determine refire cooldown duration in seconds for condition-driven manual profiles.
    JA: 条件駆動手動プロファイルの再発火抑制クールダウン秒数を決定する。
    """
    period = int(getattr(normalized.execution, "period_seconds", 0) or 0)
    if period > 0:
        return period
    return _MANUAL_MIN_COOLDOWN_SECONDS


async def _check_manual_condition_profile(
    profile: Any,
    tracker: SchedulerStateTracker,
    execute_profile: Callable[[str], Awaitable[None]],
) -> None:
    """
    EN: Evaluate conditions for a manual trigger profile and dispatch execution if met.
    JA: 手動トリガープロファイルの条件を評価し、満たされている場合に実行をディスパッチする。
    """
    try:
        normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
    except Exception as exc:  # noqa: BLE001
        logger.debug("manual profile normalize failed (%s): %s", profile.id, exc)
        return

    schedule = getattr(normalized, "schedule", None)
    if not schedule or getattr(schedule, "kind", "") != "manual":
        return  # 時刻トリガー (cron / interval / once) は APScheduler 側が担当

    conditions = getattr(normalized, "conditions", None)
    children = getattr(conditions, "children", None) or []
    if not children:
        return  # 条件未設定の「手動実行のみ」は自動発火させない

    cooldown = _manual_cooldown_seconds(profile, normalized)
    if tracker.cooldown_active(profile.id, cooldown):
        return

    # 対象サーバーごとに条件を評価し、いずれか 1 つでも成立すれば発火する。
    fired = False
    for server_id in _manual_target_server_ids(profile, normalized):
        try:
            runtime = build_runtime_state(server_id or None)
            reasons: list[str] = []
            ok = evaluate_conditions(conditions, runtime, tracker, reasons)
        except Exception as exc:  # noqa: BLE001
            logger.debug(
                "manual condition evaluation failed (%s, server=%s): %s",
                profile.id,
                server_id,
                exc,
            )
            continue
        if ok:
            logger.info("Manual condition profile %s fired (server=%s)", profile.id, server_id)
            fired = True
            break

    if fired:
        asyncio.create_task(execute_profile(profile.id))

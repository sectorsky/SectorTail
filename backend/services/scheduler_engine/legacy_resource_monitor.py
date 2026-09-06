"""
条件駆動プロファイルの発火ループ。

旧 trigger_type=resource プロファイルの監視に加え、
[AUDIT-01 修正] 新形式 (trigger_type='composite') で
スケジュール種別が「条件 / 手動実行のみ」(schedule.kind == 'manual') の
プロファイルも定期的に条件評価し、条件を満たした場合に能動的に
発火 (execute_profile を呼び出す) するようにした。

旧実装では ``_register_profile`` が manual プロファイルを
「APScheduler ジョブ無し」として登録スキップするだけで、
UI 上で条件 (CPU > 90% が 60 秒継続、プレイヤー参加 等) を設定しても
それを評価して発火させるワーカーが存在しなかった (= 設定が沈黙していた)。
本モジュールのループがその発火ディスパッチャの役割を担う。

ポーリング周期は 10 秒 (CPU 負荷と応答性のバランス)。
同一プロファイルの連続発火を防ぐため、プロファイル側の
execution.max_runs_per_period / period_seconds と、
評価後の tracker.mark_run (= _execute_profile 内で呼ばれる) に
基づくクールダウンを利用する。

scheduler_service.py を 300 行程度に保つために分離した。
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
    """旧 resource プロファイルと manual (条件駆動) プロファイルを
    一定間隔でチェックする無限ループ。"""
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
                        # [AUDIT-01] 新形式の条件駆動 (manual) プロファイル
                        await _check_manual_condition_profile(
                            profile, tracker, execute_profile
                        )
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


def _manual_target_server_ids(profile: Any, normalized: Any) -> list[str]:
    """条件評価の対象となるサーバー ID 一覧を返す (空 = グローバル)。"""
    ids: list[str] = []
    if profile.server_id:
        ids.append(profile.server_id)
    for sid in getattr(normalized.targets, "server_ids", []) or []:
        if sid and sid not in ids:
            ids.append(sid)
    # 対象指定が無いプロファイルはグローバル (server_id 空) として 1 回評価する
    return ids or [""]


def _manual_cooldown_seconds(profile: Any, normalized: Any) -> int:
    """manual プロファイルの再発火抑制時間を決定する。

    優先順位:
      1. execution.max_runs_per_period / period_seconds が設定されていれば
         period_seconds をクールダウンとして使う。
      2. それ以外は _MANUAL_MIN_COOLDOWN_SECONDS の下限。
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
    """[AUDIT-01] schedule.kind == 'manual' のプロファイルの条件を評価し、
    成立していれば発火する。"""
    try:
        normalized = normalize_profile_config(
            profile.trigger_type, profile.trigger_config, profile.server_id
        )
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
            logger.info(
                "Manual condition profile %s fired (server=%s)", profile.id, server_id
            )
            fired = True
            break

    if fired:
        asyncio.create_task(execute_profile(profile.id))

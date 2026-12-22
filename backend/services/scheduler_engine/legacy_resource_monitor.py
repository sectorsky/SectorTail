# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Monitor and evaluation loop for resource-driven and conditional manual scheduler profiles.
JA: リソース駆動型および条件付き手動スケジューラプロファイルを監視・評価するバックグラウンドループ。
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
from typing import Any, Awaitable, Callable, Optional

from .condition_eval import _is_event_kind, evaluate_conditions
from .cron_utils import is_within_schedule_window
from .models import ConditionGroup, ConditionLeaf
from .normalize import collect_referenced_server_ids, normalize_profile_config
from .runtime_resolver import build_runtime_state
from .server_status_bridge import check_server_tag_filter
from .state_tracker import SchedulerStateTracker

logger = logging.getLogger(__name__)

# EN: Condition polling interval in seconds balanced for responsive player-join event detection.
# JA: プレイヤー参加イベント等の条件を迅速に検知するための条件評価ポーリング間隔（秒）。
_MONITOR_INTERVAL_SECONDS = 5

# EN: Minimum cooldown floor (seconds) for purely continuous metric manual profiles without explicit period.
# JA: 明示的な期間制限がない継続メトリクス系手動プロファイルの多重発火防止クールダウン下限（秒）。
_MANUAL_MIN_COOLDOWN_SECONDS = 60


async def monitor_legacy_resource_profiles(
    is_running: Callable[[], bool],
    tracker: SchedulerStateTracker,
    execute_profile: Callable[..., Awaitable[Any]],
    *,
    deps_provider: Optional[Callable[[], dict[str, Any]]] = None,
) -> None:
    """
    EN: Background loop evaluating resource profiles and condition-driven manual profiles.
    JA: リソースプロファイルおよび条件駆動手動プロファイルを定期評価するバックグラウンドループ。
    """
    while is_running():
        try:
            import database as db_module
            from models import MinecraftServer, SchedulerProfile
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload

            async with db_module.AsyncSessionLocal() as db:
                result = await db.execute(
                    select(SchedulerProfile).where(SchedulerProfile.is_enabled == True)  # noqa: E712
                )
                profiles = result.scalars().all()
                srv_result = await db.execute(
                    select(MinecraftServer).options(selectinload(MinecraftServer.tags))
                )
                all_servers = list(srv_result.scalars().all())
                deps_snapshot = deps_provider() if deps_provider else {}
                for profile in profiles:
                    if profile.trigger_type == "resource":
                        # 旧形式 (後方互換)
                        await _check_legacy_resource(profile, tracker, execute_profile)
                    elif profile.trigger_type == "composite":
                        # 新形式の条件駆動 (manual) プロファイル
                        await _check_manual_condition_profile(
                            profile,
                            tracker,
                            execute_profile,
                            all_servers=all_servers,
                            deps_snapshot=deps_snapshot,
                        )
        except Exception as exc:  # noqa: BLE001
            logger.error("Resource/condition monitor error: %s", str(exc))
        await asyncio.sleep(_MONITOR_INTERVAL_SECONDS)


async def _check_legacy_resource(
    profile: Any,
    tracker: SchedulerStateTracker,
    execute_profile: Callable[..., Awaitable[Any]],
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


def _has_event_leaf(node: Any) -> bool:
    """
    EN: Return True when a condition tree contains at least one event-based leaf condition.
    JA: 条件ツリー内にイベント型の条件リーフが1つ以上含まれているかを判定する。
    """
    if isinstance(node, ConditionGroup):
        return any(_has_event_leaf(child) for child in node.children)
    if isinstance(node, ConditionLeaf):
        return _is_event_kind(node.category, node.kind) or (node.category == "player" and node.kind == "specific_player")
    return False


def _manual_cooldown_seconds(profile: Any, normalized: Any, *, event_driven: bool = False) -> int:
    """
    EN: Determine refire cooldown duration in seconds for condition-driven manual profiles.
    JA: 条件駆動手動プロファイルの再発火抑制クールダウン秒数を決定する。
    """
    period = int(getattr(normalized.execution, "period_seconds", 0) or 0)
    if period > 0:
        return period
    # EN: Event-driven profiles use monotonic sequence consumption instead of forcing a 60s lockout
    #     so distinct consecutive player joins still trigger promptly.
    # JA: イベント駆動プロファイルでは連番消費により同一イベント重複を防ぐため、明示指定が無い限り 60 秒固定ブロックを行わない。
    if event_driven:
        return 0
    return _MANUAL_MIN_COOLDOWN_SECONDS


# EN: Maximum unconsumed events drained per profile per monitor tick to prevent unbounded bursts.
# JA: 突発的な大量イベントによるループ滞留を防ぐための 1 監視周期あたりの最大イベント排出上限。
_MAX_EVENT_DRAIN_PER_TICK = 16


def _extract_primary_trigger_meta(matched_metas: list[dict[str, Any]]) -> dict[str, Any]:
    """
    EN: Merge matched condition event metadata, prioritizing records carrying player, backup, or detail context.
    JA: 成立条件のイベントメタ情報を統合する（プレイヤー・バックアップ・詳細情報を持つ記録を優先）。
    """
    merged: dict[str, Any] = {}
    for item in matched_metas or ():
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            if value in (None, ""):
                continue
            if key not in merged or key in ("event_kind", "trigger_reason") and merged.get("player"):
                merged[key] = value
    # EN: Keep the event_kind/trigger_reason from the entry providing player context when combined with AND.
    # JA: AND 条件で複数イベントが成立した場合はプレイヤー情報を持つイベントの種別を優先保持する。
    for item in matched_metas or ():
        if isinstance(item, dict) and item.get("player"):
            if item.get("event_kind"):
                merged["event_kind"] = item["event_kind"]
            if item.get("trigger_reason"):
                merged["trigger_reason"] = item["trigger_reason"]
            break
    return merged


def _dispatch_execute_profile(
    execute_profile: Callable[..., Awaitable[Any]],
    profile_id: str,
    *,
    trigger_meta: Optional[dict[str, Any]] = None,
    queue_if_running: bool = False,
) -> None:
    """
    EN: Dispatch profile execution passing skip_conditions, trigger_meta, and queue_if_running when supported.
    JA: 呼び出し先の対応引数に応じて skip_conditions / trigger_meta / queue_if_running を安全に渡して起動する。
    """
    has_var_kw = False
    param_names: set[str] = set()
    try:
        sig = inspect.signature(execute_profile)
        for param in sig.parameters.values():
            if param.kind == inspect.Parameter.VAR_KEYWORD:
                has_var_kw = True
            else:
                param_names.add(param.name)
    except (ValueError, TypeError):
        pass

    kwargs: dict[str, Any] = {}
    if has_var_kw or "skip_conditions" in param_names:
        kwargs["skip_conditions"] = True
    if trigger_meta and (has_var_kw or "trigger_meta" in param_names):
        kwargs["trigger_meta"] = dict(trigger_meta)
    if queue_if_running and (has_var_kw or "queue_if_running" in param_names):
        kwargs["queue_if_running"] = True

    asyncio.create_task(execute_profile(profile_id, **kwargs))


async def _check_manual_condition_profile(
    profile: Any,
    tracker: SchedulerStateTracker,
    execute_profile: Callable[..., Awaitable[Any]],
    *,
    all_servers: Optional[list[Any]] = None,
    deps_snapshot: Optional[dict[str, Any]] = None,
) -> None:
    """
    EN: Evaluate conditions for a manual trigger profile against profile/leaf target servers and dispatch execution if met.
    JA: プロファイル範囲および各条件リーフの対象サーバーに対して手動トリガープロファイルの条件・時間帯・依存関係を評価し実行する。
    """
    try:
        normalized = normalize_profile_config(profile.trigger_type, profile.trigger_config, profile.server_id)
    except Exception as exc:  # noqa: BLE001
        logger.debug("manual profile normalize failed (%s): %s", profile.id, str(exc))
        return

    schedule = getattr(normalized, "schedule", None)
    if not schedule or getattr(schedule, "kind", "") != "manual":
        return  # 時刻トリガー (cron / interval / once) は APScheduler 側が担当

    conditions = getattr(normalized, "conditions", None)
    children = getattr(conditions, "children", None) or []
    if not children:
        return  # 条件未設定の「手動実行のみ」は自動発火させない

    in_win, _ = is_within_schedule_window(schedule)
    if not in_win:
        return

    event_driven = _has_event_leaf(conditions)
    cooldown = _manual_cooldown_seconds(profile, normalized, event_driven=event_driven)
    if cooldown > 0 and tracker.cooldown_active(profile.id, cooldown):
        return

    referenced_sids = collect_referenced_server_ids(normalized, profile)
    servers_by_id = {s.id: s for s in (all_servers or [])}
    eval_sid: Optional[str] = profile.server_id or None
    if eval_sid:
        server_obj = servers_by_id.get(eval_sid)
        if server_obj is not None and check_server_tag_filter(normalized.execution, server_obj):
            return

    for _drain_idx in range(_MAX_EVENT_DRAIN_PER_TICK):
        fired = False
        pending_consumed: list[tuple[str, str, int]] = []
        matched_metas: list[dict[str, Any]] = []
        has_more = False
        try:
            runtime = build_runtime_state(eval_sid)
            runtime["read_only"] = False
            runtime["consume_events"] = True
            runtime["_pending_consumed_events"] = pending_consumed
            runtime["_matched_event_metas"] = matched_metas
            runtime["dependencies"] = dict(deps_snapshot or {})
            runtime["profile_id"] = profile.id
            if eval_sid is None and len(referenced_sids) == 1:
                runtime["default_target_server_id"] = referenced_sids[0]
            reasons: list[str] = []
            fired = evaluate_conditions(conditions, runtime, tracker, reasons)
            has_more = bool(runtime.get("_has_more_unconsumed_events"))
            if fired:
                logger.info("Manual condition profile %s fired (server=%s)", profile.id, eval_sid)
        except Exception as exc:  # noqa: BLE001
            logger.debug(
                "manual condition evaluation failed (%s, server=%s): %s",
                profile.id,
                eval_sid,
                str(exc),
            )
            break

        if not fired:
            break
        for sid, lkey, seq in pending_consumed:
            tracker.mark_leaf_consumed_seq(sid, lkey, seq)
        primary_meta = _extract_primary_trigger_meta(matched_metas)
        _dispatch_execute_profile(
            execute_profile,
            profile.id,
            trigger_meta=primary_meta,
            queue_if_running=event_driven,
        )
        if not has_more or cooldown > 0 or not pending_consumed:
            break

# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Catalog of automation events (When), state conditions (If), operators, and presets shared with the UI.
JA: UI と共有するオートメーションのイベント（When）・状態条件（If）・演算子・プリセットの定義カタログ。
"""

from __future__ import annotations

from .models import GROUP_CATEGORY, STATE_CHANGED

# EN: List order matches the order shown in the UI selectors.
# JA: 並び順は UI の選択肢の表示順と一致させる。
EVENT_CATEGORIES: list[str] = [
    "player",
    "server_state",
    "state",
    "backup",
    "world",
    "log",
    "update",
    "automation",
    "external",
    "system",
]
CONDITION_CATEGORIES: list[str] = [
    "event",
    "server_group",
    "player",
    "server_state",
    "time",
    "host",
    "mc_perf",
    "world",
    "log",
    "dependency",
]


def _category(category: str) -> dict:
    return {
        "id": category,
        "label_key": f"automation.cat.{category}",
        "description_key": f"automation.cat_desc.{category}",
    }


def _event(
    kind: str,
    *,
    scope: str = "server",
    provides: tuple[str, ...] = (),
    filter_kind: str | None = None,
    filter_required: bool = False,
) -> dict:
    """
    EN: Build an event descriptor. `provides` lists the run-context groups that Discord placeholders depend on.
    JA: イベント定義を生成する。`provides` は Discord プレースホルダーが依存する実行コンテキストの種類を表す。
    """
    return {
        "id": kind,
        "category": kind.split(".", 1)[0],
        "label_key": f"automation.event.{kind}",
        "description_key": f"automation.event_desc.{kind}",
        "scope": scope,
        "provides": list(provides),
        "filter": filter_kind,
        "filter_required": filter_required,
    }


_PLAYER = ("player",)
_PLAYER_DETAIL = ("player", "detail")
_DETAIL = ("detail",)
_BACKUP = ("backup", "detail")

# EN: Only events that some code path actually records are listed, so users never pick one that cannot fire.
# JA: 決して発火しない項目を選ばせないよう、実際に記録処理が存在するイベントだけを掲載する。
EVENT_KINDS: list[dict] = [
    _event("player.join", provides=_PLAYER, filter_kind="player"),
    _event("player.leave", provides=_PLAYER, filter_kind="player"),
    _event("player.join_from_empty", provides=_PLAYER, filter_kind="player"),
    _event("player.last_left", provides=_PLAYER, filter_kind="player"),
    _event("player.first_join", provides=_PLAYER_DETAIL, filter_kind="player"),
    _event("player.kick", provides=_PLAYER_DETAIL, filter_kind="player"),
    _event("player.ban", provides=_PLAYER_DETAIL, filter_kind="player"),
    _event("player.whitelist_reject", provides=_PLAYER_DETAIL, filter_kind="player"),
    _event("player.login_failed", provides=_PLAYER_DETAIL, filter_kind="player"),
    _event("server_state.start_begin"),
    _event("server_state.start_complete"),
    _event("server_state.stop_begin"),
    _event("server_state.stop_complete"),
    _event("server_state.crashed"),
    _event("server_state.start_failed"),
    _event("server_state.force_killed"),
    _event("server_state.unresponsive", provides=_DETAIL),
    _event("server_state.watchdog_kill"),
    _event("server_state.cpu_quota_exceeded"),
    _event("server_state.sleep_enter", provides=_DETAIL),
    _event("server_state.sleep_exit", provides=_DETAIL),
    _event(STATE_CHANGED, scope="condition"),
    _event("backup.started"),
    _event("backup.completed", provides=_BACKUP),
    _event("backup.failed", provides=_BACKUP),
    _event("backup.aborted", provides=_BACKUP),
    _event("backup.verified_ok", provides=_BACKUP),
    _event("backup.restore_started"),
    _event("backup.restore_completed"),
    _event("backup.restore_failed"),
    _event("backup.restore_verify_failed"),
    _event("world.save_start", provides=_DETAIL),
    _event("world.save_complete", provides=_DETAIL),
    _event("world.auto_save", provides=_DETAIL),
    _event("world.save_failed", provides=_DETAIL),
    _event("world.playerdata_save_failed", provides=_DETAIL),
    _event("world.world_file_changed", provides=_DETAIL),
    _event("world.world_corrupted", provides=_DETAIL),
    _event("log.line", provides=_DETAIL, filter_kind="text", filter_required=True),
    _event("log.error_log", provides=_DETAIL),
    _event("log.warning_log", provides=_DETAIL),
    _event("log.exception", provides=_DETAIL),
    _event("log.fatal", provides=_DETAIL),
    _event("log.load_warning", provides=_DETAIL),
    _event("log.chat"),
    _event("log.command_executed", provides=_DETAIL),
    _event("update.plugin_update_detected"),
    _event("update.mod_update_detected"),
    _event("update.apply_done"),
    _event("update.apply_failed"),
    _event("update.added"),
    _event("update.removed"),
    _event("update.version_changed"),
    _event("automation.started", scope="global", filter_kind="automation"),
    _event("automation.succeeded", scope="global", filter_kind="automation"),
    _event("automation.failed", scope="global", provides=_DETAIL, filter_kind="automation"),
    _event("automation.finished", scope="global", filter_kind="automation"),
    _event("automation.aborted", scope="global", filter_kind="automation"),
    _event("automation.registered", scope="global", filter_kind="automation"),
    _event("automation.updated", scope="global", filter_kind="automation"),
    _event("automation.manual_run", scope="global", filter_kind="automation"),
    *(
        _event(f"external.{kind}", scope="any", provides=_DETAIL, filter_kind="value")
        for kind in (
            "webhook",
            "http_health_changed",
            "file_created",
            "file_modified",
            "file_deleted",
            "port_open",
            "port_close",
            "process_started",
            "process_stopped",
            "api_value",
            "queue_count",
            "rcon_response",
        )
    ),
    _event("system.app_started", scope="global"),
]
EVENT_KINDS_BY_ID: dict[str, dict] = {entry["id"]: entry for entry in EVENT_KINDS}
EXTERNAL_EVENT_KINDS: frozenset[str] = frozenset(
    entry["id"].split(".", 1)[1] for entry in EVENT_KINDS if entry["category"] == "external"
)
# EN: Events a dry run can inject. Text and condition based events need live input instead of a synthetic record.
# JA: ドライランで仮想発生させられるイベント。文字列・条件型は疑似記録では再現できないため対象外とする。
MOCKABLE_EVENT_KINDS: tuple[str, ...] = tuple(
    entry["id"] for entry in EVENT_KINDS if entry["id"] not in (STATE_CHANGED, "log.line")
)


def _condition(
    category: str,
    kind: str,
    value_type: str,
    default_op: str = "eq",
    *,
    unit: str | None = None,
    value_choices: tuple[str, ...] = (),
    server_scoped: bool = True,
    group_only: bool = False,
) -> dict:
    """
    EN: Build a state condition descriptor consumed by the condition editor.
    JA: 条件エディターが利用する状態条件の定義を生成する。
    """
    entry: dict = {
        "category": category,
        "id": kind,
        "label_key": f"automation.cond.{category}.{kind}",
        "description_key": f"automation.cond_desc.{category}.{kind}",
        "placeholder_key": f"automation.cond_placeholder.{category}.{kind}",
        "example_key": f"automation.cond_example.{category}.{kind}",
        "value_type": value_type,
        "default_op": default_op,
        "server_scoped": server_scoped,
        "group_only": group_only,
    }
    if unit:
        entry["unit"] = unit
    if value_choices:
        entry["value_choices"] = list(value_choices)
    return entry


def _host(kind: str, value_type: str, default_op: str, *, unit: str | None = None, value_choices: tuple[str, ...] = ()) -> dict:
    return _condition(
        "host", kind, value_type, default_op, unit=unit, value_choices=value_choices, server_scoped=False
    )


CONDITION_KINDS: list[dict] = [
    _condition(GROUP_CATEGORY, "player_count", "number", "le", server_scoped=False, group_only=True),
    _condition(GROUP_CATEGORY, "running_count", "number", "ge", server_scoped=False, group_only=True),
    _condition("player", "count", "number", "ge"),
    _condition("player", "count_change", "number", "ne"),
    _condition("player", "specific_player", "string", "eq"),
    _condition("player", "played_minutes", "number", "ge", unit="min"),
    _condition(
        "server_state",
        "status",
        "enum",
        "eq",
        value_choices=("running", "stopped", "starting", "stopping", "crashed"),
    ),
    _condition("server_state", "maintenance_mode", "bool", "eq"),
    _condition("server_state", "consecutive_start_failed", "number", "ge"),
    _condition("server_state", "exit_code_eq", "number", "eq"),
    _condition("time", "between", "time_range", "between", server_scoped=False),
    _host("cpu_percent", "percent", "ge", unit="%"),
    _host("ram_percent", "percent", "ge", unit="%"),
    _host("ram_free_mb", "number", "le", unit="MB"),
    _host("swap_percent", "percent", "ge", unit="%"),
    _host("disk_percent", "percent", "ge", unit="%"),
    _host("disk_free_gb", "number", "le", unit="GB"),
    _host("disk_io_mbps", "number", "ge", unit="MB/s"),
    _host("load_average", "number", "ge"),
    _host("net_bandwidth_mbps", "number", "ge", unit="Mbps"),
    _host("process_count", "number", "ge"),
    _host("host_uptime_minutes", "number", "ge", unit="min"),
    _host(
        "power_state",
        "enum",
        "eq",
        value_choices=("ac", "battery", "charging", "low_power", "unknown"),
    ),
    _condition("mc_perf", "tps", "number", "le", unit="tps"),
    _condition("mc_perf", "mspt", "number", "ge", unit="ms"),
    _condition("mc_perf", "tick_lag_ms", "number", "ge", unit="ms"),
    _condition("mc_perf", "process_cpu_percent", "percent", "ge", unit="%"),
    _condition("mc_perf", "process_memory_mb", "number", "ge", unit="MB"),
    _condition("mc_perf", "entity_count", "number", "ge"),
    _condition("mc_perf", "tile_entity_count", "number", "ge"),
    _condition("mc_perf", "chunk_loads_per_sec", "number", "ge", unit="/s"),
    _condition("mc_perf", "world_size_gb", "number", "ge", unit="GB"),
    _condition("mc_perf", "world_growth_mb", "number", "ge", unit="MB"),
    _condition("world", "no_save_for_minutes", "number", "ge", unit="min"),
    _condition("log", "no_log_for_minutes", "number", "ge", unit="min"),
    _condition("dependency", "task_succeeded", "task_ref", server_scoped=False),
    _condition("dependency", "task_failed", "task_ref", server_scoped=False),
    _condition("dependency", "task_finished", "task_ref", server_scoped=False),
    _condition("dependency", "task_aborted", "task_ref", server_scoped=False),
    _condition("dependency", "all_succeeded", "task_ref_list", server_scoped=False),
    _condition("dependency", "any_failed", "task_ref_list", server_scoped=False),
    _condition("dependency", "chain_completed", "task_ref_list", server_scoped=False),
]
CONDITION_KINDS_BY_ID: dict[tuple[str, str], dict] = {(k["category"], k["id"]): k for k in CONDITION_KINDS}


COMPARISON_OPERATORS: list[dict] = [
    {"id": "eq", "label_key": "automation.op.eq", "description_key": "automation.op_desc.eq"},
    {"id": "ne", "label_key": "automation.op.ne", "description_key": "automation.op_desc.ne"},
    {"id": "ge", "label_key": "automation.op.ge", "description_key": "automation.op_desc.ge"},
    {"id": "le", "label_key": "automation.op.le", "description_key": "automation.op_desc.le"},
    {"id": "gt", "label_key": "automation.op.gt", "description_key": "automation.op_desc.gt"},
    {"id": "lt", "label_key": "automation.op.lt", "description_key": "automation.op_desc.lt"},
    {"id": "between", "label_key": "automation.op.between", "description_key": "automation.op_desc.between"},
    {"id": "not_between", "label_key": "automation.op.not_between", "description_key": "automation.op_desc.not_between"},
    {"id": "contains", "label_key": "automation.op.contains", "description_key": "automation.op_desc.contains"},
    {
        "id": "not_contains",
        "label_key": "automation.op.not_contains",
        "description_key": "automation.op_desc.not_contains",
    },
    {"id": "starts_with", "label_key": "automation.op.starts_with", "description_key": "automation.op_desc.starts_with"},
    {"id": "ends_with", "label_key": "automation.op.ends_with", "description_key": "automation.op_desc.ends_with"},
    {"id": "regex", "label_key": "automation.op.regex", "description_key": "automation.op_desc.regex"},
    {"id": "exists", "label_key": "automation.op.exists", "description_key": "automation.op_desc.exists"},
    {"id": "not_exists", "label_key": "automation.op.not_exists", "description_key": "automation.op_desc.not_exists"},
    {"id": "one_of", "label_key": "automation.op.one_of", "description_key": "automation.op_desc.one_of"},
    {"id": "none_of", "label_key": "automation.op.none_of", "description_key": "automation.op_desc.none_of"},
]


EDGE_KINDS: list[dict] = [
    {"id": "", "label_key": "automation.edge.none"},
    {"id": "rising", "label_key": "automation.edge.rising"},
    {"id": "falling", "label_key": "automation.edge.falling"},
    {"id": "changed", "label_key": "automation.edge.changed"},
    {"id": "increased", "label_key": "automation.edge.increased"},
    {"id": "decreased", "label_key": "automation.edge.decreased"},
    {"id": "recovered", "label_key": "automation.edge.recovered"},
]


CRON_PRESETS: list[dict] = [
    {"id": "every_minute", "label_key": "automation.preset.every_minute", "cron": "* * * * *"},
    {"id": "every_5_minutes", "label_key": "automation.preset.every_5_minutes", "cron": "*/5 * * * *"},
    {"id": "every_30_minutes", "label_key": "automation.preset.every_30_minutes", "cron": "*/30 * * * *"},
    {"id": "hourly", "label_key": "automation.preset.hourly", "cron": "0 * * * *"},
    {"id": "every_6_hours", "label_key": "automation.preset.every_6_hours", "cron": "0 */6 * * *"},
    {"id": "daily_3am", "label_key": "automation.preset.daily_3am", "cron": "0 3 * * *"},
    {"id": "daily_midnight", "label_key": "automation.preset.daily_midnight", "cron": "0 0 * * *"},
    {"id": "weekly_mon", "label_key": "automation.preset.weekly_mon", "cron": "0 3 * * MON"},
    {"id": "weekdays_only", "label_key": "automation.preset.weekdays_only", "cron": "0 3 * * MON-FRI"},
    {"id": "weekends_only", "label_key": "automation.preset.weekends_only", "cron": "0 3 * * SAT,SUN"},
    {"id": "monthly_first", "label_key": "automation.preset.monthly_first", "cron": "0 3 1 * *"},
    {"id": "monthly_last", "label_key": "automation.preset.monthly_last", "cron": "0 3 L * *"},
]


SCHEDULE_KINDS: list[dict] = [
    {"id": "cron", "label_key": "automation.kind.cron", "description_key": "automation.kind_desc.cron"},
    {"id": "interval", "label_key": "automation.kind.interval", "description_key": "automation.kind_desc.interval"},
    {"id": "once", "label_key": "automation.kind.once", "description_key": "automation.kind_desc.once"},
    {"id": "manual", "label_key": "automation.kind.manual", "description_key": "automation.kind_desc.manual"},
]


def get_definitions() -> dict:
    """
    EN: Return the full automation catalog consumed by the frontend editors.
    JA: フロントエンドの編集画面が利用するオートメーション定義一式を返す。
    """
    return {
        "event_categories": [_category(c) for c in EVENT_CATEGORIES],
        "events": EVENT_KINDS,
        "condition_categories": [_category(c) for c in CONDITION_CATEGORIES],
        "condition_kinds": CONDITION_KINDS,
        "operators": COMPARISON_OPERATORS,
        "edges": EDGE_KINDS,
        "cron_presets": CRON_PRESETS,
        "schedule_kinds": SCHEDULE_KINDS,
        "mockable_events": list(MOCKABLE_EVENT_KINDS),
    }

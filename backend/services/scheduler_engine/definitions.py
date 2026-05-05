"""
トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。

UI / バックエンドで共通利用する「カテゴリと条件種別」の一覧を
i18n キー化して保持する。表示文言はハードコードしない方針のため
本モジュールは 'label_key' のみ提供する (実テキストは data/lang/*.json)。
"""
from __future__ import annotations

# 統合トリガーカテゴリ。要件 4 章に準拠。
CATEGORIES: list[dict] = [
    {"id": "time", "label_key": "scheduler.cat.time"},
    {"id": "host", "label_key": "scheduler.cat.host"},
    {"id": "mc_perf", "label_key": "scheduler.cat.mc_perf"},
    {"id": "server_state", "label_key": "scheduler.cat.server_state"},
    {"id": "player", "label_key": "scheduler.cat.player"},
    {"id": "world", "label_key": "scheduler.cat.world"},
    {"id": "backup", "label_key": "scheduler.cat.backup"},
    {"id": "update", "label_key": "scheduler.cat.update"},
    {"id": "log", "label_key": "scheduler.cat.log"},
    {"id": "dependency", "label_key": "scheduler.cat.dependency"},
    {"id": "external", "label_key": "scheduler.cat.external"},
    {"id": "manual", "label_key": "scheduler.cat.manual"},
]


def _k(category: str, kind: str, value_type: str = "none", default_op: str = "eq") -> dict:
    return {
        "category": category,
        "id": kind,
        "label_key": f"scheduler.cond.{category}.{kind}",
        "value_type": value_type,
        "default_op": default_op,
    }


# 条件種別。実評価が可能なものは condition_eval.py に対応ロジックがある。
# 評価未実装のものでも UI で設定可能とし、評価時はベストエフォート (skip = true) とする。
CONDITION_KINDS: list[dict] = [
    # ホスト
    _k("host", "cpu_percent", "percent", "ge"),
    _k("host", "cpu_temp", "number", "ge"),
    _k("host", "ram_percent", "percent", "ge"),
    _k("host", "ram_free_mb", "number", "le"),
    _k("host", "swap_percent", "percent", "ge"),
    _k("host", "disk_percent", "percent", "ge"),
    _k("host", "disk_free_gb", "number", "le"),
    _k("host", "disk_io_mbps", "number", "ge"),
    _k("host", "load_average", "number", "ge"),
    _k("host", "net_bandwidth_mbps", "number", "ge"),
    _k("host", "net_anomaly", "bool", "eq"),
    _k("host", "process_count", "number", "ge"),
    _k("host", "host_uptime_minutes", "number", "ge"),
    _k("host", "power_state", "enum", "eq"),
    _k("host", "host_started", "event"),
    _k("host", "logon", "event"),
    _k("host", "idle", "bool", "eq"),
    _k("host", "wake_from_sleep", "event"),
    # MC 性能
    _k("mc_perf", "tps", "number", "le"),
    _k("mc_perf", "mspt", "number", "ge"),
    _k("mc_perf", "tick_lag_ms", "number", "ge"),
    _k("mc_perf", "entity_count", "number", "ge"),
    _k("mc_perf", "tile_entity_count", "number", "ge"),
    _k("mc_perf", "chunk_load_load", "number", "ge"),
    _k("mc_perf", "world_size_gb", "number", "ge"),
    _k("mc_perf", "world_growth_mb", "number", "ge"),
    # サーバー状態
    _k("server_state", "start_begin", "event"),
    _k("server_state", "start_complete", "event"),
    _k("server_state", "stop_begin", "event"),
    _k("server_state", "stop_complete", "event"),
    _k("server_state", "crashed", "event"),
    _k("server_state", "force_killed", "event"),
    _k("server_state", "unresponsive", "event"),
    _k("server_state", "start_failed", "event"),
    _k("server_state", "consecutive_start_failed", "number", "ge"),
    _k("server_state", "watchdog_kill", "event"),
    _k("server_state", "sleep_enter", "event"),
    _k("server_state", "sleep_exit", "event"),
    _k("server_state", "exit_code_eq", "number", "eq"),
    # プレイヤー
    _k("player", "count", "number", "ge"),
    _k("player", "count_change", "number", "ne"),
    _k("player", "join_from_empty", "event"),
    _k("player", "last_left", "event"),
    _k("player", "join", "event"),
    _k("player", "leave", "event"),
    _k("player", "first_join", "event"),
    _k("player", "join_during_sleep", "event"),
    _k("player", "specific_player", "string", "eq"),
    _k("player", "permission_group", "string", "eq"),
    _k("player", "afk_count", "number", "ge"),
    _k("player", "login_failed", "event"),
    _k("player", "kick", "event"),
    _k("player", "ban", "event"),
    _k("player", "whitelist_reject", "event"),
    # 保存・ワールド
    _k("world", "save_start", "event"),
    _k("world", "save_complete", "event"),
    _k("world", "save_failed", "event"),
    _k("world", "auto_save", "event"),
    _k("world", "no_save_for_minutes", "number", "ge"),
    _k("world", "world_file_changed", "event"),
    _k("world", "world_corrupted", "event"),
    _k("world", "playerdata_save_failed", "event"),
    _k("world", "dimension_size_growth_mb", "number", "ge"),
    # バックアップ
    _k("backup", "started", "event"),
    _k("backup", "completed", "event"),
    _k("backup", "failed", "event"),
    _k("backup", "aborted", "event"),
    _k("backup", "verified_ok", "event"),
    _k("backup", "verified_failed", "event"),
    _k("backup", "rotation_done", "event"),
    _k("backup", "size_changed_mb", "number", "ge"),
    _k("backup", "restore_started", "event"),
    _k("backup", "restore_completed", "event"),
    _k("backup", "restore_failed", "event"),
    _k("backup", "restore_verify_failed", "event"),
    # 更新
    _k("update", "server_update_detected", "event"),
    _k("update", "plugin_update_detected", "event"),
    _k("update", "mod_update_detected", "event"),
    _k("update", "download_done", "event"),
    _k("update", "apply_done", "event"),
    _k("update", "apply_failed", "event"),
    _k("update", "added", "event"),
    _k("update", "removed", "event"),
    _k("update", "version_changed", "event"),
    _k("update", "incompatible", "event"),
    # ログ
    _k("log", "match_string", "string", "contains"),
    _k("log", "match_regex", "string", "regex"),
    _k("log", "no_log_for_minutes", "number", "ge"),
    _k("log", "error_log", "event"),
    _k("log", "warning_log", "event"),
    _k("log", "exception", "event"),
    _k("log", "fatal", "event"),
    _k("log", "load_warning", "event"),
    _k("log", "chat", "event"),
    _k("log", "command_executed", "event"),
    _k("log", "rcon_response", "string", "contains"),
    _k("log", "missing_log", "event"),
    # 依存
    _k("dependency", "task_started", "task_ref", "eq"),
    _k("dependency", "task_succeeded", "task_ref", "eq"),
    _k("dependency", "task_finished", "task_ref", "eq"),
    _k("dependency", "task_failed", "task_ref", "eq"),
    _k("dependency", "task_aborted", "task_ref", "eq"),
    _k("dependency", "task_timeout", "task_ref", "eq"),
    _k("dependency", "task_exit_code", "number", "eq"),
    _k("dependency", "all_succeeded", "task_ref_list", "eq"),
    _k("dependency", "any_failed", "task_ref_list", "eq"),
    _k("dependency", "chain_completed", "task_ref_list", "eq"),
    # 外部
    _k("external", "webhook", "string", "eq"),
    _k("external", "http_health_changed", "string", "eq"),
    _k("external", "file_created", "string", "eq"),
    _k("external", "file_modified", "string", "eq"),
    _k("external", "file_deleted", "string", "eq"),
    _k("external", "port_open", "number", "eq"),
    _k("external", "port_close", "number", "eq"),
    _k("external", "process_started", "string", "eq"),
    _k("external", "process_stopped", "string", "eq"),
    _k("external", "api_value_eq", "string", "eq"),
    _k("external", "queue_count", "number", "ge"),
    # 手動・システム
    _k("manual", "manual_run", "event"),
    _k("manual", "registered", "event"),
    _k("manual", "updated", "event"),
    _k("manual", "system_started", "event"),
    _k("manual", "logon", "event"),
    _k("manual", "session_changed", "event"),
    _k("manual", "idle", "event"),
    _k("manual", "wake_from_sleep", "event"),
]


COMPARISON_OPERATORS: list[dict] = [
    {"id": "eq", "label_key": "scheduler.op.eq"},
    {"id": "ne", "label_key": "scheduler.op.ne"},
    {"id": "ge", "label_key": "scheduler.op.ge"},
    {"id": "le", "label_key": "scheduler.op.le"},
    {"id": "gt", "label_key": "scheduler.op.gt"},
    {"id": "lt", "label_key": "scheduler.op.lt"},
    {"id": "between", "label_key": "scheduler.op.between"},
    {"id": "not_between", "label_key": "scheduler.op.not_between"},
    {"id": "contains", "label_key": "scheduler.op.contains"},
    {"id": "not_contains", "label_key": "scheduler.op.not_contains"},
    {"id": "starts_with", "label_key": "scheduler.op.starts_with"},
    {"id": "ends_with", "label_key": "scheduler.op.ends_with"},
    {"id": "regex", "label_key": "scheduler.op.regex"},
    {"id": "exists", "label_key": "scheduler.op.exists"},
    {"id": "not_exists", "label_key": "scheduler.op.not_exists"},
    {"id": "one_of", "label_key": "scheduler.op.one_of"},
    {"id": "none_of", "label_key": "scheduler.op.none_of"},
]


EDGE_KINDS: list[dict] = [
    {"id": "", "label_key": "scheduler.edge.none"},
    {"id": "rising", "label_key": "scheduler.edge.rising"},
    {"id": "falling", "label_key": "scheduler.edge.falling"},
    {"id": "changed", "label_key": "scheduler.edge.changed"},
    {"id": "increased", "label_key": "scheduler.edge.increased"},
    {"id": "decreased", "label_key": "scheduler.edge.decreased"},
    {"id": "recovered", "label_key": "scheduler.edge.recovered"},
]


CRON_PRESETS: list[dict] = [
    {"id": "every_minute", "label_key": "scheduler.preset.every_minute", "cron": "* * * * *"},
    {"id": "every_5_minutes", "label_key": "scheduler.preset.every_5_minutes", "cron": "*/5 * * * *"},
    {"id": "every_30_minutes", "label_key": "scheduler.preset.every_30_minutes", "cron": "*/30 * * * *"},
    {"id": "hourly", "label_key": "scheduler.preset.hourly", "cron": "0 * * * *"},
    {"id": "every_6_hours", "label_key": "scheduler.preset.every_6_hours", "cron": "0 */6 * * *"},
    {"id": "daily_3am", "label_key": "scheduler.preset.daily_3am", "cron": "0 3 * * *"},
    {"id": "daily_midnight", "label_key": "scheduler.preset.daily_midnight", "cron": "0 0 * * *"},
    {"id": "weekly_mon", "label_key": "scheduler.preset.weekly_mon", "cron": "0 3 * * MON"},
    {"id": "weekdays_only", "label_key": "scheduler.preset.weekdays_only", "cron": "0 3 * * MON-FRI"},
    {"id": "weekends_only", "label_key": "scheduler.preset.weekends_only", "cron": "0 3 * * SAT,SUN"},
    {"id": "monthly_first", "label_key": "scheduler.preset.monthly_first", "cron": "0 3 1 * *"},
    {"id": "monthly_last", "label_key": "scheduler.preset.monthly_last", "cron": "0 3 L * *"},
    {"id": "yearly", "label_key": "scheduler.preset.yearly", "cron": "0 3 1 1 *"},
]


def get_definitions() -> dict:
    """フロントへ返却する定義データ一式。"""
    return {
        "categories": CATEGORIES,
        "condition_kinds": CONDITION_KINDS,
        "operators": COMPARISON_OPERATORS,
        "edges": EDGE_KINDS,
        "cron_presets": CRON_PRESETS,
        "schedule_kinds": [
            {"id": "cron", "label_key": "scheduler.kind.cron"},
            {"id": "interval", "label_key": "scheduler.kind.interval"},
            {"id": "once", "label_key": "scheduler.kind.once"},
            {"id": "manual", "label_key": "scheduler.kind.manual"},
        ],
    }

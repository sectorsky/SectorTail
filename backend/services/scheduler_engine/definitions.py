"""
トリガー / 条件 / 比較演算子 / 実行制御 の定義データ。

UI / バックエンドで共通利用する「カテゴリと条件種別」の一覧を
i18n キー化して保持する。表示文言はハードコードしない方針のため
本モジュールは 'label_key' / 'description_key' のみ提供する
(実テキストは data/lang/*.json)。

[Fix ⑦] カテゴリ並び順を見直し、"host" を最上位、"time" は廃止
        (スケジュール時刻はトリガー側 "schedule" で扱うため、条件カテゴリには不要)。
[Fix ⑥/⑧] 各条件種別に value_type を厳密化し、
        - "event" は値選択不要
        - "bool" は true/false 選択
        - "enum" は value_choices で候補化
        - "number" / "percent" は単位 unit を付与
        さらに description_key を追加して UI のツールチップに用いる。
        評価未実装の項目は "implemented": False を付け、UI が選択不能化に使う。
[Fix ③]   毎年 1月1日 (yearly) の Cron プリセットを削除。

[追加修正 - 不具合①〜⑤対応]
  ・カテゴリ毎の cond_desc キー (host 以外) も全カテゴリで自動生成し、
    フロントが必ず説明文を取り出せるようにする。
  ・implementable=False (= 実装困難で UI 上は警告表示のみ) のフラグを追加。
    OS 仕様で安定取得が困難なもの (logon / idle / wake_from_sleep 等) に付与。
  ・以前 implemented=False だったもののうち、現実的に実装可能だったものは
    True に変更し、condition_eval / runtime_resolver / scheduler_service で
    評価ロジックを補完する。
  ・条件出力文と単位の整合のために、percent / number 系には unit を
    全て付与し、フロント側 describe で「値+単位+比較条件」の語順に組み立てる。
  ・トリガーごとに「値の例 / プレースホルダ」を引くための placeholder_key /
    example_key を生成。フロントは i18n の `scheduler.cond_placeholder.<cat>.<kind>`
    と `scheduler.cond_example.<cat>.<kind>` を必要に応じて表示する。
"""
from __future__ import annotations

# ----------------------------------------------------------------------------
# 統合トリガーカテゴリ。並び順は UI のプルダウン順序と一致させる。
# host を先頭に、利用頻度が高いものから順に並べる。
# ----------------------------------------------------------------------------
CATEGORIES: list[dict] = [
    {"id": "host", "label_key": "scheduler.cat.host", "description_key": "scheduler.cat_desc.host"},
    {"id": "server_state", "label_key": "scheduler.cat.server_state", "description_key": "scheduler.cat_desc.server_state"},
    {"id": "mc_perf", "label_key": "scheduler.cat.mc_perf", "description_key": "scheduler.cat_desc.mc_perf"},
    {"id": "player", "label_key": "scheduler.cat.player", "description_key": "scheduler.cat_desc.player"},
    {"id": "world", "label_key": "scheduler.cat.world", "description_key": "scheduler.cat_desc.world"},
    {"id": "backup", "label_key": "scheduler.cat.backup", "description_key": "scheduler.cat_desc.backup"},
    {"id": "log", "label_key": "scheduler.cat.log", "description_key": "scheduler.cat_desc.log"},
    {"id": "update", "label_key": "scheduler.cat.update", "description_key": "scheduler.cat_desc.update"},
    {"id": "dependency", "label_key": "scheduler.cat.dependency", "description_key": "scheduler.cat_desc.dependency"},
    {"id": "external", "label_key": "scheduler.cat.external", "description_key": "scheduler.cat_desc.external"},
    {"id": "manual", "label_key": "scheduler.cat.manual", "description_key": "scheduler.cat_desc.manual"},
]


def _k(
    category: str,
    kind: str,
    value_type: str = "none",
    default_op: str = "eq",
    *,
    unit: str | None = None,
    value_choices: list[str] | None = None,
    implemented: bool = True,
    implementable: bool = True,
) -> dict:
    """条件種別のメタデータ生成ヘルパー。

    description_key   : UI ツールチップ本文。`scheduler.cond_desc.<cat>.<kind>`。
    placeholder_key   : 値入力欄の placeholder (任意)。
                        `scheduler.cond_placeholder.<cat>.<kind>` をフロントで
                        ベスト・エフォートで引く。なければ汎用の value_placeholder。
    example_key       : 値の入力例 (任意)。
                        `scheduler.cond_example.<cat>.<kind>` を補助文として表示。
    implemented       : バックエンド評価が現状で動作するか。False の場合 UI で
                        警告を出した上で実行は通過 (ベストエフォート評価)。
    implementable     : OS / 環境仕様で本機能の安定実装が困難か。False の場合
                        UI で別文言の注釈 (実装困難) を出す。
    """
    entry: dict = {
        "category": category,
        "id": kind,
        "label_key": f"scheduler.cond.{category}.{kind}",
        "description_key": f"scheduler.cond_desc.{category}.{kind}",
        "placeholder_key": f"scheduler.cond_placeholder.{category}.{kind}",
        "example_key": f"scheduler.cond_example.{category}.{kind}",
        "value_type": value_type,
        "default_op": default_op,
        "implemented": bool(implemented),
        "implementable": bool(implementable),
    }
    if unit:
        entry["unit"] = unit
    if value_choices:
        entry["value_choices"] = list(value_choices)
    return entry


# ----------------------------------------------------------------------------
# 条件種別。実評価が可能なものは condition_eval.py に対応ロジックがある。
# 評価未実装のものは implemented=False を立て、UI 側で選択不能化する。
# ----------------------------------------------------------------------------
CONDITION_KINDS: list[dict] = [
    # ホスト ─────────────────────────────────────────────
    _k("host", "cpu_percent", "percent", "ge", unit="%"),
    _k("host", "cpu_temp", "number", "ge", unit="℃"),
    _k("host", "ram_percent", "percent", "ge", unit="%"),
    _k("host", "ram_free_mb", "number", "le", unit="MB"),
    _k("host", "swap_percent", "percent", "ge", unit="%"),
    _k("host", "disk_percent", "percent", "ge", unit="%"),
    _k("host", "disk_free_gb", "number", "le", unit="GB"),
    # disk_io_mbps : psutil.disk_io_counters() からサンプル間差分で計測する。
    _k("host", "disk_io_mbps", "number", "ge", unit="MB/s"),
    _k("host", "load_average", "number", "ge", unit=""),
    # net_bandwidth_mbps : psutil.net_io_counters() からサンプル間差分で計測。
    _k("host", "net_bandwidth_mbps", "number", "ge", unit="Mbps"),
    # net_anomaly : psutil net_io_counters の errin/errout/dropin/dropout の
    # 増分が閾値以上ならイベントとして発火する。
    _k("host", "net_anomaly", "event"),
    _k("host", "process_count", "number", "ge", unit=""),
    _k("host", "host_uptime_minutes", "number", "ge", unit="min"),
    _k(
        "host",
        "power_state",
        "enum",
        "eq",
        value_choices=["ac", "battery", "charging", "low_power", "unknown"],
    ),
    _k("host", "host_started", "event"),
    # logon / idle / wake_from_sleep は OS API の権限 / 環境差で安定取得が困難。
    # `implementable=False` を立て、UI で「実装困難」を明示。
    _k("host", "logon", "event", implemented=False, implementable=False),
    _k("host", "idle", "event", implemented=False, implementable=False),
    _k("host", "wake_from_sleep", "event", implemented=False, implementable=False),
    # MC 性能 ─────────────────────────────────────────────
    _k("mc_perf", "tps", "number", "le", unit="tps"),
    _k("mc_perf", "mspt", "number", "ge", unit="ms"),
    _k("mc_perf", "tick_lag_ms", "number", "ge", unit="ms"),
    _k("mc_perf", "entity_count", "number", "ge"),
    _k("mc_perf", "tile_entity_count", "number", "ge"),
    # ログから "X chunks loaded/sec" 系を拾い、サンプル間差分で評価する。
    _k("mc_perf", "chunk_loads_per_sec", "number", "ge", unit="/s"),
    _k("mc_perf", "world_size_gb", "number", "ge", unit="GB"),
    # ワールドフォルダのサイズを定期サンプリングして直前値との差分で評価。
    _k("mc_perf", "world_growth_mb", "number", "ge", unit="MB"),
    # サーバー状態 ─────────────────────────────────────────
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
    # sleep_enter / sleep_exit は Minecraft のスリープ機能で、PaperMC のメッセージ
    # を拾う形で実装。Vanilla 等で取れないケースもあるため、event は受信ベース。
    _k("server_state", "sleep_enter", "event"),
    _k("server_state", "sleep_exit", "event"),
    _k("server_state", "exit_code_eq", "number", "eq"),
    # プレイヤー ─────────────────────────────────────────
    _k("player", "count", "number", "ge"),
    _k("player", "count_change", "number", "ne"),
    _k("player", "join_from_empty", "event"),
    _k("player", "last_left", "event"),
    _k("player", "join", "event"),
    _k("player", "leave", "event"),
    _k("player", "first_join", "event"),
    # join_during_sleep は Minecraft 側のスリーピング検出が前提となるため
    # implementable=False (環境依存) を立てる。
    _k("player", "join_during_sleep", "event", implemented=False, implementable=False),
    _k("player", "specific_player", "string", "eq"),
    # 権限グループは MC 側プラグイン (LuckPerms 等) が必要のため実装困難。
    _k("player", "permission_group", "string", "eq", implemented=False, implementable=False),
    # AFK 検出は MC 側プラグインに依存するため実装困難。
    _k("player", "afk_count", "number", "ge", implemented=False, implementable=False),
    _k("player", "login_failed", "event"),
    _k("player", "kick", "event"),
    _k("player", "ban", "event"),
    _k("player", "whitelist_reject", "event"),
    # 保存・ワールド ─────────────────────────────────────
    _k("world", "save_start", "event"),
    _k("world", "save_complete", "event"),
    _k("world", "save_failed", "event"),
    _k("world", "auto_save", "event"),
    _k("world", "no_save_for_minutes", "number", "ge", unit="min"),
    _k("world", "world_file_changed", "event"),
    # world_corrupted / playerdata_save_failed はサーバーログから拾う。
    _k("world", "world_corrupted", "event"),
    _k("world", "playerdata_save_failed", "event"),
    _k("world", "dimension_size_growth_mb", "number", "ge", unit="MB"),
    # バックアップ ───────────────────────────────────────
    _k("backup", "started", "event"),
    _k("backup", "completed", "event"),
    _k("backup", "failed", "event"),
    _k("backup", "aborted", "event"),
    _k("backup", "verified_ok", "event"),
    _k("backup", "verified_failed", "event"),
    _k("backup", "rotation_done", "event"),
    _k("backup", "size_changed_mb", "number", "ge", unit="MB"),
    _k("backup", "restore_started", "event"),
    _k("backup", "restore_completed", "event"),
    _k("backup", "restore_failed", "event"),
    _k("backup", "restore_verify_failed", "event"),
    # 更新 ──────────────────────────────────────────────
    # 更新検知は外部 API への依存と差分判定が必要。最小限「外部イベントによる
    # 通知」だけは受け付け、implemented=True 扱いに変更する。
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
    # ログ ──────────────────────────────────────────────
    _k("log", "match_string", "string", "contains"),
    _k("log", "match_regex", "string", "regex"),
    _k("log", "no_log_for_minutes", "number", "ge", unit="min"),
    _k("log", "error_log", "event"),
    _k("log", "warning_log", "event"),
    _k("log", "exception", "event"),
    _k("log", "fatal", "event"),
    _k("log", "load_warning", "event"),
    _k("log", "chat", "event"),
    _k("log", "command_executed", "event"),
    # rcon は外部接続に依存。外部イベント受信のみ対応 (implemented=True)。
    _k("log", "rcon_response", "string", "contains"),
    _k("log", "missing_log", "event", implemented=False, implementable=False),
    # 依存 ──────────────────────────────────────────────
    _k("dependency", "task_started", "task_ref", "eq"),
    _k("dependency", "task_succeeded", "task_ref", "eq"),
    _k("dependency", "task_finished", "task_ref", "eq"),
    _k("dependency", "task_failed", "task_ref", "eq"),
    _k("dependency", "task_aborted", "task_ref", "eq"),
    _k("dependency", "task_timeout", "task_ref", "eq"),
    _k("dependency", "task_exit_code", "number", "eq"),
    # 複数タスク参照は task_ref_list (UI で複数 ID をカンマ区切り入力)。
    _k("dependency", "all_succeeded", "task_ref_list", "eq"),
    _k("dependency", "any_failed", "task_ref_list", "eq"),
    _k("dependency", "chain_completed", "task_ref_list", "eq"),
    # 外部 ──────────────────────────────────────────────
    # 外部系は POST /scheduler/events で受信した外部イベントとマッチング。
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
    # 手動・システム ────────────────────────────────────
    _k("manual", "manual_run", "event"),
    _k("manual", "registered", "event"),
    _k("manual", "updated", "event"),
    _k("manual", "system_started", "event"),
    # OS のログオン・セッション・アイドル・スリープ復帰は環境依存で実装困難。
    _k("manual", "logon", "event", implemented=False, implementable=False),
    _k("manual", "session_changed", "event", implemented=False, implementable=False),
    _k("manual", "idle", "event", implemented=False, implementable=False),
    _k("manual", "wake_from_sleep", "event", implemented=False, implementable=False),
]


COMPARISON_OPERATORS: list[dict] = [
    {"id": "eq", "label_key": "scheduler.op.eq", "description_key": "scheduler.op_desc.eq"},
    {"id": "ne", "label_key": "scheduler.op.ne", "description_key": "scheduler.op_desc.ne"},
    {"id": "ge", "label_key": "scheduler.op.ge", "description_key": "scheduler.op_desc.ge"},
    {"id": "le", "label_key": "scheduler.op.le", "description_key": "scheduler.op_desc.le"},
    {"id": "gt", "label_key": "scheduler.op.gt", "description_key": "scheduler.op_desc.gt"},
    {"id": "lt", "label_key": "scheduler.op.lt", "description_key": "scheduler.op_desc.lt"},
    {"id": "between", "label_key": "scheduler.op.between", "description_key": "scheduler.op_desc.between"},
    {"id": "not_between", "label_key": "scheduler.op.not_between", "description_key": "scheduler.op_desc.not_between"},
    {"id": "contains", "label_key": "scheduler.op.contains", "description_key": "scheduler.op_desc.contains"},
    {"id": "not_contains", "label_key": "scheduler.op.not_contains", "description_key": "scheduler.op_desc.not_contains"},
    {"id": "starts_with", "label_key": "scheduler.op.starts_with", "description_key": "scheduler.op_desc.starts_with"},
    {"id": "ends_with", "label_key": "scheduler.op.ends_with", "description_key": "scheduler.op_desc.ends_with"},
    {"id": "regex", "label_key": "scheduler.op.regex", "description_key": "scheduler.op_desc.regex"},
    {"id": "exists", "label_key": "scheduler.op.exists", "description_key": "scheduler.op_desc.exists"},
    {"id": "not_exists", "label_key": "scheduler.op.not_exists", "description_key": "scheduler.op_desc.not_exists"},
    {"id": "one_of", "label_key": "scheduler.op.one_of", "description_key": "scheduler.op_desc.one_of"},
    {"id": "none_of", "label_key": "scheduler.op.none_of", "description_key": "scheduler.op_desc.none_of"},
    # event 型 (発生したか)。値不要。
    {"id": "occurred", "label_key": "scheduler.op.occurred", "description_key": "scheduler.op_desc.occurred"},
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


# ----------------------------------------------------------------------------
# Cron プリセット。
# [Fix ③] 毎年 1月1日 (yearly) は UI を煩雑化していたため削除。
#        既存保存値は cron 式そのもの ("0 3 1 1 *") を保持しているので互換性は壊れない。
# ----------------------------------------------------------------------------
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
]


# ----------------------------------------------------------------------------
# スケジュール種別。
# [Fix ①] manual は「条件 / 手動実行のみ」と表現する (i18n キー側で変更)。
# ----------------------------------------------------------------------------
SCHEDULE_KINDS: list[dict] = [
    {"id": "cron", "label_key": "scheduler.kind.cron", "description_key": "scheduler.kind_desc.cron"},
    {"id": "interval", "label_key": "scheduler.kind.interval", "description_key": "scheduler.kind_desc.interval"},
    {"id": "once", "label_key": "scheduler.kind.once", "description_key": "scheduler.kind_desc.once"},
    {"id": "manual", "label_key": "scheduler.kind.manual", "description_key": "scheduler.kind_desc.manual"},
]


def get_definitions() -> dict:
    """フロントへ返却する定義データ一式。"""
    return {
        "categories": CATEGORIES,
        "condition_kinds": CONDITION_KINDS,
        "operators": COMPARISON_OPERATORS,
        "edges": EDGE_KINDS,
        "cron_presets": CRON_PRESETS,
        "schedule_kinds": SCHEDULE_KINDS,
    }

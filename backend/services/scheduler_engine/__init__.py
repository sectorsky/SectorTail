"""
Sector-Tail スケジューラ拡張エンジン
====================================

複合条件スケジューラのバックエンド実装をまとめたパッケージ。

責務分離:
  - models           : 条件 / スケジュール / 実行制御の Pydantic 風データ構造定義
  - definitions      : トリガー / 条件 / 比較演算子の i18n キー化された定義データ
  - cron_utils       : Cron 式の妥当性検証 / 次回実行予定算出
  - normalize        : 旧形式 (trigger_type=cron/resource) → 新統合モデルへの変換
  - describe         : 設定内容を自然言語化 (i18n キー + パラメータ)
  - state_tracker    : 単発イベント / 継続状態を覚えておくインメモリ tracker
  - condition_eval   : 条件評価 (グループ / 比較 / 時間修飾 / 抑制)
  - log_event_bridge : Minecraft ログ → tracker.record_event の橋渡し

  ---- [第1回拡張] タスクタブ ----
  - task_definitions : タスク分類 / タスク定義
  - task_normalize   : タスク配列の正規化 + 秘匿マスキング + バリデーション
  - task_handlers    : taskType ごとの実行ハンドラレジストリ
  - task_executor    : 逐次実行パイプライン

  ---- [第2回拡張] 待機 / 通知 / 外部連携 ----
  - tz_utils         : AppSetting.timezone 解決 + ZoneInfo 解析
  - task_handler_wait: 待機タスク (relative / datetime / weekly)
  - task_handler_io  : 通知 / Webhook / HTTP リクエスト

  ---- [第3回拡張] Discord / スケジュール制御 ----
  - task_handler_discord  : Discord送信 (Webhook/Bot/Embed/テンプレート/raw JSON)
  - task_handler_schedule : スケジュール有効化 / 無効化
  - discord_templates     : Discord送信テンプレート (バックエンド側参照可)
"""

# [第2回拡張] ハンドラ登録の副作用を起こすため import 必須。
# task_handlers の後ろでなければならない (レジストリが先に生成される必要)。
# [第3回拡張] Discord / スケジュール制御 ハンドラ。
# task_handlers の placeholder (_PENDING_TASKS は空になっているが、念のため
# setdefault 構造を維持しているので) を上書きせず正規ハンドラを優先する。
from . import (
    task_handler_discord,  # noqa: F401  — register('discord_send')
    task_handler_io,  # noqa: F401  — register('notify'/'webhook'/'http_request')
    task_handler_schedule,  # noqa: F401  — register('schedule_enable'/'schedule_disable')
    task_handler_wait,  # noqa: F401  — register('wait')
)
from .condition_eval import evaluate_conditions
from .cron_utils import build_cron_from_fields, next_runs_for_schedule, parse_cron_to_fields, validate_cron
from .describe import describe_conditions, describe_execution_control, describe_schedule

# [第3回] Discord テンプレート (フロント/バック共有のため公開)
from .discord_templates import DISCORD_TEMPLATES, get_discord_template
from .log_event_bridge import reset_log_index, scan_logs_and_record
from .models import (
    ConditionGroup,
    ConditionLeaf,
    ExecutionControl,
    NormalizedProfile,
    ScheduleSpec,
)
from .normalize import normalize_profile_config, serialize_profile_config
from .state_tracker import SchedulerStateTracker

# 第1回拡張: タスク定義 / 正規化 / ハンドラ
from .task_definitions import (
    ALL_TASKS,
    TASK_CATEGORIES,
    get_all_tasks,
    get_task_categories,
    get_task_definition,
    is_task_dangerous,
    secret_fields_for,
    task_handler_id,
)
from .task_handlers import (
    TaskExecContext,
    TaskExecResult,
    run_task,
)
from .task_handlers import (
    get_handler as get_task_handler,
)
from .task_handlers import (
    register as register_task_handler,
)
from .task_normalize import (
    DEFAULT_META as TASK_DEFAULT_META,
)
from .task_normalize import (
    TASK_TYPE_ALIASES,
    is_sensitive_key,
    mask_task_for_log,
    mask_tasks_for_log,
    normalize_task,
    normalize_task_list,
    parse_tasks_field,
    validate_task,
    visible_params,
)
from .tz_utils import (
    DEFAULT_TIMEZONE as TASK_DEFAULT_TIMEZONE,
)

# tz_utils 公開
from .tz_utils import (
    get_app_timezone,
    now_in,
    parse_local_datetime,
    resolve_task_timezone,
    resolve_zoneinfo,
)

__all__ = [
    "NormalizedProfile",
    "ScheduleSpec",
    "ConditionGroup",
    "ConditionLeaf",
    "ExecutionControl",
    "normalize_profile_config",
    "serialize_profile_config",
    "validate_cron",
    "next_runs_for_schedule",
    "parse_cron_to_fields",
    "build_cron_from_fields",
    "describe_schedule",
    "describe_conditions",
    "describe_execution_control",
    "evaluate_conditions",
    "SchedulerStateTracker",
    "scan_logs_and_record",
    "reset_log_index",
    # 第1回拡張
    "TASK_CATEGORIES",
    "ALL_TASKS",
    "get_task_categories",
    "get_all_tasks",
    "get_task_definition",
    "secret_fields_for",
    "is_task_dangerous",
    "task_handler_id",
    "TASK_DEFAULT_META",
    "TASK_TYPE_ALIASES",
    "normalize_task",
    "normalize_task_list",
    "parse_tasks_field",
    "mask_task_for_log",
    "mask_tasks_for_log",
    "validate_task",
    "visible_params",
    "is_sensitive_key",
    "TaskExecContext",
    "TaskExecResult",
    "register_task_handler",
    "get_task_handler",
    "run_task",
    # 第2回拡張
    "get_app_timezone",
    "resolve_task_timezone",
    "resolve_zoneinfo",
    "now_in",
    "parse_local_datetime",
    "TASK_DEFAULT_TIMEZONE",
    # 第3回拡張
    "DISCORD_TEMPLATES",
    "get_discord_template",
]

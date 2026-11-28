# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: SectorTail advanced composite scheduler engine package.
JA: SectorTail 複合条件スケジューラエンジンパッケージ。

Modules:
  - models: Pydantic-style data structures for conditions, triggers, and execution controls.
  - definitions: Metadata descriptors for triggers, condition metrics, operators, and tasks.
  - cron_utils: Cron expression validation and next run schedule projections.
  - normalize: Profile configuration parsing and normalization.
  - describe: Natural language descriptions of conditions and schedules with i18n support.
  - state_tracker: In-memory tracker for server metrics, states, and log events.
  - condition_eval: Composite condition group evaluations and rule suppression.
  - log_event_bridge: Log stream scanner emitting structured events to state tracker.
  - task_definitions: Task categories, schemas, and parameter validation rules.
  - task_normalize: Sequential task array normalization and confidential secret masking.
  - task_handlers: Dynamic task handler registry and execution delegates.
  - task_executor: Pipeline executing multi-step tasks with retries and timeout controls.
  - tz_utils: Timezone resolution and local datetime parsing.
"""

# EN: Import handler modules to register task types in task_handlers._REGISTRY via decorators.
# JA: デコレータ経由で task_handlers._REGISTRY へタスク型を登録するため各ハンドラモジュールをインポート。
from . import (
    task_handler_discord,  # noqa: F401  — register('discord_send')
    task_handler_io,  # noqa: F401  — register('notify'/'webhook'/'http_request')
    task_handler_schedule,  # noqa: F401  — register('schedule_enable'/'schedule_disable')
    task_handler_wait,  # noqa: F401  — register('wait')
)
from .condition_eval import evaluate_conditions
from .cron_utils import build_cron_from_fields, next_runs_for_schedule, parse_cron_to_fields, validate_cron
from .describe import describe_conditions, describe_execution_control, describe_schedule

# EN: Discord notification templates shared across frontend and backend.
# JA: フロントエンドおよびバックエンド間で共有されるDiscord通知テンプレート。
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

# EN: Task definitions, normalization, and execution handlers.
# JA: タスク定義、正規化、および実行ハンドラ。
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
    # EN: Task categorization and metadata
    # JA: タスク分類およびメタデータ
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
    # EN: Timezone resolution utilities
    # JA: タイムゾーン解決ユーティリティ
    "get_app_timezone",
    "resolve_task_timezone",
    "resolve_zoneinfo",
    "now_in",
    "parse_local_datetime",
    "TASK_DEFAULT_TIMEZONE",
    # EN: Discord templates
    # JA: Discord テンプレート
    "DISCORD_TEMPLATES",
    "get_discord_template",
]

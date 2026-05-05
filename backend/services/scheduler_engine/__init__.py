"""
Sector-Tail スケジューラ拡張エンジン
====================================

複合条件スケジューラのバックエンド実装をまとめたパッケージ。

責務分離:
  - models       : 条件 / スケジュール / 実行制御の Pydantic 風データ構造定義
  - definitions  : トリガー / 条件 / 比較演算子の i18n キー化された定義データ
  - cron_utils   : Cron 式の妥当性検証 / 次回実行予定算出
  - normalize    : 旧形式 (trigger_type=cron/resource) → 新統合モデルへの変換
  - describe     : 設定内容を自然言語化 (i18n キー + パラメータ)
  - state_tracker: 単発イベント / 継続状態を覚えておくインメモリ tracker
  - condition_eval: 条件評価 (グループ / 比較 / 時間修飾 / 抑制)
  - log_event_bridge: Minecraft ログ → tracker.record_event の橋渡し
"""

from .models import (
    NormalizedProfile,
    ScheduleSpec,
    ConditionGroup,
    ConditionLeaf,
    ExecutionControl,
)
from .normalize import normalize_profile_config, serialize_profile_config
from .cron_utils import validate_cron, next_runs_for_schedule, parse_cron_to_fields, build_cron_from_fields
from .describe import describe_schedule, describe_conditions, describe_execution_control
from .condition_eval import evaluate_conditions
from .state_tracker import SchedulerStateTracker
from .log_event_bridge import scan_logs_and_record, reset_log_index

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
]

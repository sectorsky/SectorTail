// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: TypeScript type definitions for unified scheduler profiles, triggers, conditions, and targets.
 * JA: 統合スケジューラプロファイル、トリガー、条件、および対象セレクターに関する型定義。
 */

import type {
  TaskCategoryDef,
  TaskCommonMetaDefaults,
  TaskDefinition,
} from './taskTypes'

export type CronFieldMode = 'any' | 'single' | 'list' | 'range' | 'step' | 'raw'

export interface CronFieldSpec {
  mode: CronFieldMode
  value?: number
  values?: number[]
  start?: number
  end?: number
  step?: number
  expr?: string
}

export interface CronFieldsState {
  second: CronFieldSpec
  minute: CronFieldSpec
  hour: CronFieldSpec
  day: CronFieldSpec
  month: CronFieldSpec
  weekday: CronFieldSpec
  year: CronFieldSpec
}

export type ScheduleKind = 'cron' | 'interval' | 'once' | 'manual'

export interface ScheduleSpec {
  kind: ScheduleKind
  cron: string
  seconds: string
  year: string
  timezone: string
  interval_seconds: number
  run_at: string
  start_at: string
  end_at: string
  time_window_start: string
  time_window_end: string
  delay_seconds: number
  jitter_seconds: number
  builder_state?: { fields?: CronFieldsState; mode?: 'easy' | 'advanced' | 'raw'; preset?: string }
}

export interface ConditionLeaf {
  id: string
  type?: 'leaf'
  category: string
  kind: string
  operator: string
  value?: any
  value2?: any
  duration_seconds?: number
  within_seconds?: number
  debounce_seconds?: number
  cooldown_seconds?: number
  occurrences?: number
  occurrences_window_seconds?: number
  edge?: string
  negate?: boolean
  target_server_id?: string
}

export interface ConditionGroup {
  id: string
  type: 'group'
  op: 'and' | 'or'
  negate?: boolean
  children: Array<ConditionGroup | ConditionLeaf>
}

export type ConditionNode = ConditionGroup | ConditionLeaf

/**
 * EN: Execution control policy governing cooldowns, timeouts, retries, and concurrency limits.
 * JA: クールダウン、タイムアウト、再試行、および同時実行制限を制御する実行ポリシー。
 */
export interface ExecutionControl {
  only_when_empty: boolean
  only_when_running: boolean
  only_when_stopped: boolean
  only_when_healthy: boolean
  only_when_unhealthy: boolean
  only_when_maintenance: boolean
  if_already_running: 'skip' | 'wait' | 'cancel_previous'
  exclusive_group: string
  max_runs_per_period: number
  period_seconds: number
  require_confirmation: boolean
  include_tags: string[]
  exclude_tags: string[]
}

export interface TargetSelector {
  mode: 'single' | 'all' | 'list' | 'tags' | 'status' | 'global'
  server_ids: string[]
  tags: string[]
  status: string[]
}

export interface NormalizedProfileConfig {
  version: number
  schedule: ScheduleSpec
  conditions: ConditionGroup
  execution: ExecutionControl
  targets: TargetSelector
}

export interface CategoryDef {
  id: string
  label_key: string
  description_key?: string
}

export type ConditionValueType =
  | 'number'
  | 'percent'
  | 'bool'
  | 'event'
  | 'enum'
  | 'string'
  | 'task_ref'
  | 'task_ref_list'
  | 'none'

export interface ConditionKindDef {
  category: string
  id: string
  label_key: string
  description_key?: string
  placeholder_key?: string
  example_key?: string
  value_type: ConditionValueType | string
  default_op: string
  unit?: string
  value_choices?: string[]
  /**
 * EN: Indicates whether condition evaluation is supported by backend engine.
 * JA: バックエンド評価エンジンで実装がサポートされているかを示すフラグ。
 */
  implemented?: boolean
  /**
 * EN: Backward compatibility flag assumed to be true.
 * JA: 互換性維持フラグ（常にtrueを想定）。
 */
  implementable?: boolean
}

export interface OperatorDef {
  id: string
  label_key: string
  description_key?: string
}

export interface CronPresetDef {
  id: string
  label_key: string
  cron: string
}

export interface ScheduleKindDef {
  id: string
  label_key: string
  description_key?: string
}

/**
 * EN: Complete scheduler definition catalog served to frontend.
 * JA: フロントエンドへ提供されるスケジューラ定義カタログ一式。
 */
export interface SchedulerDefinitions {
  categories: CategoryDef[]
  condition_kinds: ConditionKindDef[]
  operators: OperatorDef[]
  edges: { id: string; label_key: string }[]
  cron_presets: CronPresetDef[]
  schedule_kinds: ScheduleKindDef[]
  /**
 * EN: Ordered task category descriptors for dropdown selector.
 * JA: プルダウンセレクター用タスク分類一覧。
 */
  task_categories?: TaskCategoryDef[]
  /** タスク種別定義一覧。 */
  tasks?: TaskDefinition[]
  /** タスク共通メタの初期値。 */
  task_default_meta?: TaskCommonMetaDefaults
}

export interface CronPreviewResult {
  valid: boolean
  reason?: string | null
  cron: string
  seconds: string
  year: string
  fields: CronFieldsState
  description: { key: string; params: any; fallback: string }
  next_runs: string[]
}

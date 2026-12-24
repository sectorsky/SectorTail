// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: TypeScript types mirroring the backend When / If / Then automation model.
 * JA: バックエンドの When / If / Then モデルに対応するオートメーションの型定義。
 */

import type {
  AutomationTaskItem,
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

export type TriggerType = 'schedule' | 'event'
export type ScheduleKind = 'cron' | 'interval' | 'once' | 'manual'

/**
 * EN: Display policy of run results in the in-app notification center.
 * JA: 実行結果をアプリ内通知センターに表示する条件。
 */
export type NotificationCenterMode = 'always' | 'on_error' | 'none'

export const NOTIFICATION_CENTER_MODES: readonly NotificationCenterMode[] = ['always', 'on_error', 'none']

/** EN: Event kind that watches a condition tree. / JA: 条件ツリーを監視するイベント種別。 */
export const STATE_CHANGED = 'state.changed'

/** EN: Condition category that looks back at events. / JA: イベントの直近発生を参照する条件カテゴリ。 */
export const RECENT_EVENT_CATEGORY = 'event'

export interface ScheduleTrigger {
  type: 'schedule'
  kind: ScheduleKind
  cron: string
  seconds: string
  year: string
  timezone: string
  interval_seconds: number
  run_at: string
  jitter_seconds: number
  builder_state: { fields?: CronFieldsState; mode?: 'easy' | 'advanced' | 'raw'; preset?: string }
}

export interface EventFilter {
  operator: string
  value: any
}

export interface EventSpec {
  id: string
  kind: string
  target_server_id: string
  filter: EventFilter | null
  cooldown_seconds: number
  condition: ConditionGroup | null
  repeat_interval_seconds: number
}

export interface EventTrigger {
  type: 'event'
  events: EventSpec[]
}

export type AutomationTrigger = ScheduleTrigger | EventTrigger

export interface ConditionLeaf {
  id: string
  type: 'leaf'
  category: string
  kind: string
  operator: string
  value?: any
  value2?: any
  negate: boolean
  target_server_id: string
  duration_seconds: number
  debounce_seconds: number
  edge: string
  timezone: string
  within_seconds: number
  occurrences: number
  filter: EventFilter | null
}

export interface ConditionGroup {
  id: string
  type: 'group'
  op: 'and' | 'or'
  negate: boolean
  children: ConditionNode[]
}

export type ConditionNode = ConditionGroup | ConditionLeaf

/**
 * EN: Active period, concurrency, rate limit, approval, and tag scope applied to every run.
 * JA: すべての実行に適用する有効期間・同時実行・回数上限・承認・タグ範囲の設定。
 */
export interface ExecutionControl {
  start_at: string
  end_at: string
  delay_seconds: number
  if_already_running: 'skip' | 'wait' | 'cancel_previous'
  exclusive_group: string
  max_runs_per_period: number
  period_seconds: number
  require_confirmation: boolean
  include_tags: string[]
  exclude_tags: string[]
}

export interface AutomationDefinition {
  trigger: AutomationTrigger
  conditions: ConditionGroup
  execution: ExecutionControl
}

/** EN: Payload accepted by create and update. / JA: 作成・更新 API が受け取るペイロード。 */
export interface AutomationPayload extends AutomationDefinition {
  name: string
  tasks: Partial<AutomationTaskItem>[]
  is_enabled: boolean
  notification_center_mode: NotificationCenterMode
}

/** EN: Automation returned by the API. / JA: API が返すオートメーション。 */
/** EN: Condition category about a server group as a whole. JA: サーバーグループ全体を見る条件カテゴリ。 */
export const GROUP_CATEGORY = 'server_group'

export interface Automation extends AutomationPayload {
  id: string
  server_id: string | null
  /** EN: Server group it belongs to; server_id is null then. JA: 所属するサーバーグループ。この場合 server_id は null になる。 */
  group_id?: string | null
  last_run: string | null
  created_at: string
}

export interface CategoryDef {
  id: string
  label_key: string
  description_key?: string
}

export interface EventKindDef {
  id: string
  category: string
  label_key: string
  description_key: string
  scope: 'server' | 'global' | 'any' | 'condition'
  provides: string[]
  filter: 'player' | 'text' | 'value' | 'automation' | null
  filter_required: boolean
}

export type ConditionValueType =
  | 'number'
  | 'percent'
  | 'bool'
  | 'enum'
  | 'string'
  | 'time_range'
  | 'task_ref'
  | 'task_ref_list'

export interface ConditionKindDef {
  category: string
  id: string
  label_key: string
  description_key?: string
  placeholder_key?: string
  example_key?: string
  value_type: ConditionValueType
  default_op: string
  server_scoped: boolean
  group_only?: boolean
  unit?: string
  value_choices?: string[]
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
 * EN: Event, condition, operator, and task catalog served by the backend.
 * JA: バックエンドが提供するイベント・条件・演算子・タスクの定義カタログ。
 */
export interface AutomationDefinitions {
  event_categories: CategoryDef[]
  events: EventKindDef[]
  condition_categories: CategoryDef[]
  condition_kinds: ConditionKindDef[]
  operators: OperatorDef[]
  edges: { id: string; label_key: string }[]
  cron_presets: CronPresetDef[]
  schedule_kinds: ScheduleKindDef[]
  mockable_events: string[]
  task_categories?: TaskCategoryDef[]
  tasks?: TaskDefinition[]
  task_default_meta?: TaskCommonMetaDefaults
}

/**
 * EN: Whether run context such as player details is available: always, for some triggers only, or never.
 * JA: プレイヤー情報などの実行情報が「常に」「一部のトリガーのみ」「得られない」のどれかを表す。
 */
export type ContextAvailability = Record<string, 'always' | 'sometimes' | 'none'>

export interface AutomationPreview {
  next_runs: string[]
  context: ContextAvailability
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

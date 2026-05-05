/**
 * スケジューラ拡張モデルのフロントエンド型定義。
 * バックエンドの services/scheduler_engine/models.py と対応する。
 */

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

export interface ExecutionControl {
  only_when_idle: boolean
  only_when_empty: boolean
  only_when_running: boolean
  only_when_stopped: boolean
  only_when_healthy: boolean
  only_when_unhealthy: boolean
  only_when_maintenance: boolean
  skip_when_maintenance: boolean
  if_already_running: 'skip' | 'wait' | 'cancel_previous'
  exclusive_group: string
  max_runs_per_period: number
  period_seconds: number
  require_confirmation: boolean
  require_user_approval: boolean
  include_tags: string[]
  exclude_tags: string[]
}

export interface TargetSelector {
  mode: 'single' | 'all' | 'list' | 'tags' | 'status'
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
}

export interface ConditionKindDef {
  category: string
  id: string
  label_key: string
  value_type: string
  default_op: string
}

export interface OperatorDef {
  id: string
  label_key: string
}

export interface CronPresetDef {
  id: string
  label_key: string
  cron: string
}

export interface SchedulerDefinitions {
  categories: CategoryDef[]
  condition_kinds: ConditionKindDef[]
  operators: OperatorDef[]
  edges: { id: string; label_key: string }[]
  cron_presets: CronPresetDef[]
  schedule_kinds: { id: string; label_key: string }[]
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

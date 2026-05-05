/**
 * スケジューラ拡張モデルのフロントエンド型定義。
 * バックエンドの services/scheduler_engine/models.py と対応する。
 *
 * [Fix ⑥/⑧] ConditionKindDef に description_key / unit / value_choices /
 *           implemented を追加し、UI の値入力切替・ツールチップ表示・
 *           未実装項目の disable に利用する。
 *
 * [追加修正]
 *  - placeholder_key / example_key / implementable を追加。
 *  - OperatorDef に description_key を追加。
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
  /** UI ツールチップ用の補助テキスト i18n キー */
  description_key?: string
}

/**
 * 条件種別の値型。
 * - "number" / "percent" : 数値入力 (unit を併記)
 * - "bool"               : true / false 選択
 * - "event"              : 発生したか (値不要、operator は "occurred" 等を強制)
 * - "enum"               : value_choices からの選択
 * - "string"             : 自由文字列入力
 * - "task_ref" / "task_ref_list" : 既存タスク id 入力
 * - "none"               : 値不要
 */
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
  /** UI ツールチップ用 (任意) */
  description_key?: string
  /** 値入力欄の placeholder 翻訳キー (任意) */
  placeholder_key?: string
  /** 値入力欄の補助文言 (例) 翻訳キー (任意) */
  example_key?: string
  value_type: ConditionValueType | string
  default_op: string
  /** 数値の単位表示 (任意) */
  unit?: string
  /** enum 型のときの選択候補 */
  value_choices?: string[]
  /** バックエンドで評価が実装されているか。false の場合 UI で警告 + 控えめ表示。 */
  implemented?: boolean
  /** OS / 環境仕様で実装困難なものを示す。false の場合は別文言で警告。 */
  implementable?: boolean
}

export interface OperatorDef {
  id: string
  label_key: string
  /** ツールチップ用説明 (任意) */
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

export interface SchedulerDefinitions {
  categories: CategoryDef[]
  condition_kinds: ConditionKindDef[]
  operators: OperatorDef[]
  edges: { id: string; label_key: string }[]
  cron_presets: CronPresetDef[]
  schedule_kinds: ScheduleKindDef[]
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

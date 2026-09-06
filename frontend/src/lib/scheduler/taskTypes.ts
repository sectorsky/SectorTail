/**
 * スケジューラ「タスク」タブ拡張 — フロント側のタスク型定義。
 *
 * バックエンドの services/scheduler_engine/task_definitions.py /
 * task_normalize.py と完全に対応する。
 *
 * [第1回] 既存の TaskFieldType / TaskDefinition / SchedulerTaskItem の形を
 *         壊さないことを契約として固定する。
 * [第2回] datetime / time / weekdays / headers の値タイプを追加。
 *         show_when / advanced のメタを TaskFieldDef に追加。
 * [第3回] discord_credential / scheduler_profile / embed_fields / color
 *         の値タイプを追加。
 *         disabled_when メタを追加 (描画はするが入力不可)。
 *         meta フィールドで credential_kind 等のフロント側ヒントを伝搬。
 */

/** 利用可能コンテキスト。サーバー単位画面 / 全体管理画面で使えるか。 */
export type TaskContext = 'server' | 'global'

/** 危険度。UI のバッジ色 / 確認モーダル制御に使う。 */
export type TaskDanger = 'normal' | 'caution' | 'danger'

/** フォームフィールドの値タイプ。 */
export type TaskFieldType =
  | 'string'
  | 'int'
  | 'bool'
  | 'enum'
  | 'secret'
  | 'backup_profile'
  | 'server'
  | 'textarea'
  // 第2回追加
  | 'datetime'
  | 'time'
  | 'weekdays'
  | 'headers'
  // 第3回追加
  | 'discord_credential'
  | 'scheduler_profile'
  | 'embed_fields'
  | 'color'

/** key=value のヘッダーペア (UI 編集用)。 */
export interface HeaderPair {
  name: string
  value: string
}

/** Discord Embed のフィールド (UI 編集用)。 */
export interface EmbedFieldPair {
  name: string
  value: string
  inline?: boolean
}

/** show_when / disabled_when の条件式: 親 field 名 → 期待値 (単値 or 配列いずれか一致)。 */
export type ShowWhen = Record<string, any>

/** フォームフィールド定義 (バックエンドの _field() と 1:1)。 */
export interface TaskFieldDef {
  name: string
  value_type: TaskFieldType
  required: boolean
  default?: any
  secret: boolean
  label_key: string
  tooltip_key: string
  placeholder_key: string
  choices?: string[]
  min?: number
  max?: number
  server_scope_only?: boolean
  global_scope_only?: boolean
  /** 第2回: 他 field の値で表示・非表示を切り替える。 */
  show_when?: ShowWhen
  /** 第2回: "詳細設定" 領域に押し込むフィールド。 */
  advanced?: boolean
  /** 第3回: show_when と同形式の条件。成立時に描画はするが入力不可。 */
  disabled_when?: ShowWhen
  /** 第3回: フロント専用のヒント (例: { credential_kind: 'webhook' | 'bot' })。 */
  meta?: Record<string, any>
}

/** タスク定義 (バックエンドの _task() と 1:1)。 */
export interface TaskDefinition {
  task_type: string
  category: string
  contexts: TaskContext[]
  danger: TaskDanger
  handler: string
  schema: TaskFieldDef[]
  implemented: boolean
  secret_fields: string[]
  label_key: string
  description_key: string
  tooltip_key: string
}

/** タスク分類 (UI プルダウンの並び順そのまま)。 */
export interface TaskCategoryDef {
  id: string
  label_key: string
  description_key?: string
}

/** 共通メタの初期値 (バックエンド DEFAULT_META と一致)。 */
export interface TaskCommonMetaDefaults {
  enabled: boolean
  continue_on_failure: boolean
  retry_count: number
  retry_interval_seconds: number
  timeout_seconds: number
  label: string
}

/**
 * UI が編集する単一タスクの型。
 */
export interface SchedulerTaskItem {
  uid?: string
  task_type: string
  enabled: boolean
  continue_on_failure: boolean
  retry_count: number
  retry_interval_seconds: number
  timeout_seconds: number
  label: string
  server_id?: string | null
  params: Record<string, any>
}

/** 第3回: Discord 資格情報セット (API レスポンス形)。 */
export interface DiscordCredentialSetSafe {
  id: string
  name: string
  kind: 'webhook' | 'bot'
  scope: 'global' | 'server'
  server_id: string | null
  has_secret: boolean
  default_channel_id: string
  has_default_channel_id: boolean
  description: string
  is_enabled: boolean
  created_at?: string | null
  updated_at?: string | null
}

/** 第3回: Discord 送信テンプレート (バックエンドから配信)。 */
export interface DiscordTemplateDef {
  id: string
  label_key: string
  title_key: string
  description_key: string
  content_key: string
  color_hex: string
}

/** 第3回: スケジューラープロファイル選択用の薄い型。 */
export interface SchedulerProfileLite {
  id: string
  name: string
  server_id?: string | null
  is_enabled?: boolean
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: TypeScript interfaces and type definitions for automation task executions and parameters.
 * JA: オートメーションタスク実行、パラメータスキーマ、および結果に関する型定義。
 */

/**
 * EN: Applicable context scope (server management screen or system admin console).
 * JA: 利用可能な画面コンテキスト（サーバー個別画面またはシステム全体管理画面）。
 */
export type TaskContext = 'server' | 'global' | 'group'

/**
 * EN: Task danger severity level controlling UI badge colors and confirmation dialogs.
 * JA: UIバッジ色および確認ダイアログの表示を制御するタスク危険度レベル。
 */
export type TaskDanger = 'normal' | 'caution' | 'danger'

/**
 * EN: Form field value data type.
 * JA: フォームフィールドの値データ型。
 */
export type TaskFieldType =
  | 'string'
  | 'int'
  | 'bool'
  | 'enum'
  | 'secret'
  | 'backup_profile'
  | 'server'
  | 'textarea'
  | 'datetime'
  | 'time'
  | 'weekdays'
  | 'headers'
  | 'discord_credential'
  | 'automation_profile'
  | 'embed_fields'
  | 'color'
  | 'world_targets'

/**
 * EN: Key-value HTTP header pair representation for UI editing.
 * JA: UI編集用key=value形式HTTPヘッダーペア。
 */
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

/**
 * EN: Predicate condition map from parent field name to expected values (single value or array match).
 * JA: show_when / disabled_when用述語条件マップ（親フィールド名 → 期待値：単値または配列いずれか一致）。
 */
export type ShowWhen = Record<string, any>

/**
 * EN: Form field schema definition corresponding 1:1 with backend.
 * JA: バックエンドの_field()と1:1に対応するフォームフィールド定義。
 */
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
  /**
 * EN: Toggle visibility condition based on other field values.
 * JA: 他フィールドの値に基づいて表示・非表示を切り替える条件。
 */
  show_when?: ShowWhen
  /**
 * EN: Whether field is collapsed inside advanced settings accordion.
 * JA: 詳細設定アコーディオン領域に配置するフィールドかどうか。
 */
  advanced?: boolean
  /**
 * EN: Disabled condition predicate rendering field read-only when met.
 * JA: 成立時に要素を描画しつつ入力を無効化する条件式。
 */
  disabled_when?: ShowWhen
  /**
 * EN: Frontend-specific hints for credential kinds and input styling.
 * JA: 認証情報種別や入力スタイルを制御するフロントエンド専用ヒント。
 */
  meta?: Record<string, any>
}

/**
 * EN: Task definition descriptor corresponding 1:1 with backend.
 * JA: バックエンドの_task()と1:1に対応するタスク定義記述子。
 */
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

/**
 * EN: Task category grouping and display order descriptor.
 * JA: タスク分類カテゴリおよびプルダウン表示順記述子。
 */
export interface TaskCategoryDef {
  id: string
  label_key: string
  description_key?: string
}

/**
 * EN: Default metadata values matching backend defaults.
 * JA: バックエンド既定値と一致する共通メタデータの初期値。
 */
export interface TaskCommonMetaDefaults {
  enabled: boolean
  continue_on_failure: boolean
  retry_count: number
  retry_interval_seconds: number
  timeout_seconds: number
  label: string
}

/**
 * EN: Single task configuration instance edited by UI.
 * JA: UI上で編集される単一タスク設定インスタンスの型。
 */
export interface AutomationTaskItem {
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

/**
 * EN: Discord credential set entity returned by API.
 * JA: APIレスポンス形式のDiscord認証情報セット。
 */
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
  linked_server_count?: number
  linked_server_names?: string[]
  created_at?: string | null
  updated_at?: string | null
}

/**
 * EN: Preset Discord message template served by backend.
 * JA: バックエンドから配信されるDiscord送信プリセットテンプレート。
 */
export interface DiscordTemplateDef {
  id: string
  label_key: string
  title_key: string
  description_key: string
  content_key: string
  color_hex: string
}

/**
 * EN: Lightweight automation profile reference for selector dropdowns.
 * JA: セレクタープルダウン用の軽量オートメーションプロファイル参照型。
 */
export interface AutomationProfileLite {
  id: string
  name: string
  server_id?: string | null
  is_enabled?: boolean
}

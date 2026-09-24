/**
 * スケジューラ「タスク」タブ拡張 — 値タイプ別の入力コンポーネント集。
 *
 * [第1回・第2回基盤]
 *  - 1 ファイル 300 行制約を守る
 *  - 値タイプ追加時 (datetime/time/weekdays/headers 等) の影響範囲を小さく保つ
 *  - 各入力コンポーネントは props で完結 — どのフォームからでも再利用可能
 *
 * [第3回追加]
 *  - DiscordCredentialSelectInput : Discord 資格情報セット選択 (kind フィルタ + scope バッジ)
 *  - SchedulerProfileSelectInput  : スケジューラープロファイル選択 (同名対策補助表示)
 *  - EmbedFieldsInput             : Discord Embed の name/value/inline 配列編集
 *  - ColorInput                   : Embed 色 (#RRGGBB) を color picker + hex 直接入力
 *  - すべての input が disabled prop を受け取り、disabled_when と連動する
 *
 * UI 文言・例文・プレースホルダはすべて i18n キー経由 (ハードコード禁止)。
 *
 * [今回修正 — 数値欄の値削除許容]
 *  ・IntInput は旧実装:
 *      value={value ?? ''}
 *      onChange={e => onChange(Number.isFinite(Number(e.target.value))
 *                              ? Number(e.target.value) : 0)}
 *    のため、Number('') = 0 / Number.isFinite(0) = true となり、空欄入力時に
 *    onChange(0) が呼ばれ、親 task.params[key] が即座に 0 に上書きされる
 *    (= 初期値 0 が即再入力されたように見える) UX バグがあった。
 *  ・useNumberDraft ベースに書き換え、編集中は空欄を保持しつつ、数値として
 *    解釈できたときだけ親 params に number として反映する。
 *  ・field.min を尊重し、min 未満の値は親に伝播しない (ドラフトには残る)。
 *  ・既存の StringInput / TextareaInput / SecretInput / 各種 select 系は
 *    文字列を扱っており空文字 '' を許容する側のため、`value ?? ''` の挙動で
 *    既に空欄削除に耐えるため変更不要。
 */
'use client'
import { Minus, Plus } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import {
  normalizeEmbedFields,
  normalizeHeaders,
  normalizeWeekdays,
} from '@/lib/scheduler/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  EmbedFieldPair,
  HeaderPair,
  SchedulerProfileLite,
  TaskFieldDef,
} from '@/lib/scheduler/taskTypes'
import { useNumberDraft } from '../useNumberDraft'

/** Discord 公式ブランドカラー。外部サービス固定色のためトークン化せず HEX を保持する。 */
const DISCORD_BRAND_HEX = '#5865F2' // design-allow: discord ブランド色 (外部固定色)


export const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none transition focus:border-pastel-blue disabled:cursor-not-allowed disabled:bg-gray-100 disabled:text-gray-400 disabled:opacity-70 dark:border-dream-border dark:bg-dream-surface dark:text-white dark:disabled:bg-dream-bg/60'

interface BaseProps {
  field: TaskFieldDef
  value: any
  onChange: (next: any) => void
  disabled?: boolean
}

export function StringInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  return (
    <input
      type="text"
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value)}
      placeholder={t(field.placeholder_key)}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function SecretInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  return (
    <input
      type="password"
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value)}
      placeholder={t(field.placeholder_key)}
      autoComplete="new-password"
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

/**
 * 整数値入力。
 *
 * [今回修正]
 *  - useNumberDraft を使い、空欄編集中も値を保持できる
 *  - field.min が指定されていれば min 未満の値は親に反映しない (ドラフトには残す)
 *  - field.required や必須チェックは TaskDynamicForm / SchedulerProfileModal が
 *    submit タイミングで判定する想定 (= 入力中の空欄は許容)
 */
export function IntInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  // 親 params に数値が入っていなければ undefined として扱う (空欄表示)
  const parentNum =
    typeof value === 'number' && Number.isFinite(value) ? value : undefined
  const draft = useNumberDraft({
    value: parentNum,
    onChange,
    min: typeof field.min === 'number' ? field.min : undefined,
    integer: true,
  })
  return (
    <input
      type="number"
      inputMode="numeric"
      value={draft.text}
      onChange={(e) => draft.setText(e.target.value)}
      min={field.min}
      max={field.max}
      step={1}
      placeholder={t(field.placeholder_key)}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function BoolInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  return (
    <label className={`flex items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 dark:border-dream-border dark:bg-dream-surface ${disabled ? 'opacity-60' : ''}`}>
      <input
        type="checkbox"
        checked={!!value}
        onChange={(e) => onChange(e.target.checked)}
        disabled={disabled}
        className="h-4 w-4 accent-pink-500 disabled:cursor-not-allowed"
      />
      <span className="text-xs text-gray-600 dark:text-gray-200">
        {t(field.placeholder_key)}
      </span>
    </label>
  )
}

export function EnumInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  const choices = field.choices ?? []
  const current = value ?? choices[0] ?? ''
  return (
    <select
      value={current}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    >
      {choices.map((c) => (
        <option key={c} value={c}>
          {tryTranslate(t, `scheduler.enum.${field.name}.${c}`) ?? (c || t('scheduler.enum.empty_choice'))}
        </option>
      ))}
    </select>
  )
}

export function TextareaInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  return (
    <textarea
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value)}
      placeholder={t(field.placeholder_key)}
      rows={3}
      disabled={disabled}
      className={`${INPUT_CLS} font-mono`}
    />
  )
}

export function DateTimeInput({ value, onChange, disabled }: BaseProps) {
  // field は今後のローカライズ拡張余地として受け取るが、現状未使用
  void undefined
  return (
    <input
      type="datetime-local"
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function TimeInput({ value, onChange, disabled }: BaseProps) {
  void undefined
  return (
    <input
      type="time"
      value={value ?? ''}
      step={60}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

/** 曜日選択。日(0)〜土(6) のチップ群。 */
export function WeekdaysInput({ value, onChange, disabled }: BaseProps) {
  // field は今後のラベルカスタマイズ余地として受け取る (現状未使用)
  void undefined
  const { t } = useI18n()
  const days = normalizeWeekdays(value)
  const has = (d: number) => days.includes(d)
  const toggle = (d: number) => {
    if (disabled) return
    const next = has(d) ? days.filter((x) => x !== d) : [...days, d]
    onChange(next.sort((a, b) => a - b))
  }
  const labels = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']
  return (
    <div className={`flex flex-wrap gap-1 ${disabled ? 'opacity-60 pointer-events-none' : ''}`}>
      {labels.map((key, idx) => (
        <button
          key={idx}
          type="button"
          onClick={() => toggle(idx)}
          disabled={disabled}
          className={`min-w-0 rounded-2xl border px-3 py-1 text-xs font-bold transition disabled:cursor-not-allowed ${
            has(idx)
              ? 'border-pastel-blue bg-pastel-blue/40 text-gray-800 dark:bg-pastel-blue/30 dark:text-white'
              : 'border-pastel-blue/30 bg-white/60 text-gray-500 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
          }`}
        >
          {t(`scheduler.weekday.${key}`)}
        </button>
      ))}
    </div>
  )
}

/** HTTP / Webhook 用の headers 入力。 */
export function HeadersInput({ value, onChange, disabled }: BaseProps) {
  void undefined
  const { t } = useI18n()
  const pairs = normalizeHeaders(value)
  const setPair = (idx: number, next: HeaderPair) => {
    const arr = [...pairs]
    arr[idx] = next
    onChange(arr)
  }
  const add = () => onChange([...pairs, { name: '', value: '' }])
  const remove = (idx: number) => onChange(pairs.filter((_, i) => i !== idx))

  const isSensitive = (name: string) =>
    /authorization|token|secret|password|cookie|api[_-]?key|bearer|credential/i.test(name)

  return (
    <div className={`space-y-2 ${disabled ? 'opacity-60 pointer-events-none' : ''}`}>
      {pairs.length === 0 && (
        <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-500 dark:bg-dream-bg dark:text-gray-400">
          {t('scheduler.task_headers_empty')}
        </p>
      )}
      {pairs.map((pair, idx) => {
        const sensitive = isSensitive(pair.name)
        return (
          <div
            key={idx}
            className="grid min-w-0 grid-cols-1 gap-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]"
          >
            <input
              type="text"
              value={pair.name}
              onChange={(e) => setPair(idx, { ...pair, name: e.target.value })}
              placeholder={t('scheduler.task_headers_name_ph')}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <input
              type={sensitive ? 'password' : 'text'}
              value={pair.value}
              onChange={(e) => setPair(idx, { ...pair, value: e.target.value })}
              placeholder={t('scheduler.task_headers_value_ph')}
              autoComplete={sensitive ? 'new-password' : undefined}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <button
              type="button"
              onClick={() => remove(idx)}
              disabled={disabled}
              className="flex h-9 w-9 items-center justify-center rounded-2xl text-red-400 transition hover:bg-red-50 disabled:opacity-40 dark:hover:bg-red-500/10"
              aria-label={t('scheduler.task_headers_remove')}
            >
              <Minus size={14} />
            </button>
          </div>
        )
      })}
      <button
        type="button"
        onClick={add}
        disabled={disabled}
        className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:text-gray-200"
      >
        <Plus size={12} /> {t('scheduler.task_headers_add')}
      </button>
    </div>
  )
}

interface ServerSelectProps {
  value: string
  servers: any[]
  onChange: (next: string) => void
  disabled?: boolean
}

export function ServerSelectInput({ value, servers, onChange, disabled }: ServerSelectProps) {
  const { t } = useI18n()
  return (
    <select
      value={value || ''}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    >
      <option value="">{t('scheduler.select_server')}</option>
      {servers.map((s: any) => (
        <option key={s.id} value={s.id}>
          {s.name}
        </option>
      ))}
    </select>
  )
}

interface BackupSelectProps {
  value: string
  backupProfiles: any[]
  onChange: (next: string) => void
  disabled?: boolean
}

export function BackupProfileSelectInput({
  value,
  backupProfiles,
  onChange,
  disabled,
}: BackupSelectProps) {
  const { t } = useI18n()
  return (
    <select
      value={value || ''}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    >
      <option value="">{t('scheduler.select_backup_profile')}</option>
      {backupProfiles.map((bp: any) => (
        <option key={bp.id} value={bp.id}>
          {bp.name}
        </option>
      ))}
    </select>
  )
}

// ──────────────────────────────────────────────────────────────────────────
// [第3回追加] Discord 資格情報セット選択
// ──────────────────────────────────────────────────────────────────────────
interface DiscordCredSelectProps {
  value: string
  credentials: DiscordCredentialSetSafe[]
  onChange: (next: string) => void
  /** 'webhook' | 'bot' | undefined (= 制限なし) */
  kindFilter?: 'webhook' | 'bot'
  disabled?: boolean
}

export function DiscordCredentialSelectInput({
  value,
  credentials,
  onChange,
  kindFilter,
  disabled,
}: DiscordCredSelectProps) {
  const { t } = useI18n()
  const filtered = (credentials || []).filter((c) => {
    if (kindFilter && c.kind !== kindFilter) return false
    if (!c.is_enabled) return false
    return true
  })
  return (
    <select
      value={value || ''}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    >
      <option value="">{t('scheduler.task_field_ph.discord_credential')}</option>
      {filtered.map((c) => {
        const scopeLabel =
          c.scope === 'global'
            ? t('scheduler.discord_cred.scope_global')
            : t('scheduler.discord_cred.scope_server')
        const chTag = c.has_default_channel_id
          ? ` · ${t('scheduler.discord_cred.has_channel_short')}`
          : ''
        return (
          <option key={c.id} value={c.id}>
            {c.name} [{scopeLabel}]{chTag}
          </option>
        )
      })}
      {filtered.length === 0 && (
        <option value="" disabled>
          {t('scheduler.discord_cred.empty_options')}
        </option>
      )}
    </select>
  )
}

// ──────────────────────────────────────────────────────────────────────────
// [第3回追加] スケジューラープロファイル選択
// ──────────────────────────────────────────────────────────────────────────
interface SchedulerProfileSelectProps {
  value: string
  profiles: SchedulerProfileLite[]
  servers?: any[]
  onChange: (next: string) => void
  disabled?: boolean
}

export function SchedulerProfileSelectInput({
  value,
  profiles,
  servers,
  onChange,
  disabled,
}: SchedulerProfileSelectProps) {
  const { t } = useI18n()
  // 同名対策: 名前が複数あれば server 名 / "global" を補助表示する
  const counts: Record<string, number> = {}
  for (const p of profiles || []) counts[p.name] = (counts[p.name] || 0) + 1
  return (
    <select
      value={value || ''}
      onChange={(e) => onChange(e.target.value)}
      disabled={disabled}
      className={INPUT_CLS}
    >
      <option value="">{t('scheduler.task_field_ph.target_profile_id')}</option>
      {(profiles || []).map((p) => {
        const duplicated = (counts[p.name] || 0) > 1
        const srv = p.server_id
          ? (servers || []).find((s: any) => s.id === p.server_id)
          : null
        const ownerTag = duplicated
          ? srv
            ? ` (${srv.name})`
            : ` (${t('scheduler.scope_global')})`
          : ''
        const disabledTag = p.is_enabled === false ? ` · ${t('scheduler.disabled_suffix')}` : ''
        return (
          <option key={p.id} value={p.id}>
            {p.name}{ownerTag}{disabledTag}
          </option>
        )
      })}
    </select>
  )
}

// ──────────────────────────────────────────────────────────────────────────
// [第3回追加] Discord Embed フィールド配列編集
// ──────────────────────────────────────────────────────────────────────────
export function EmbedFieldsInput({ value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  const fields = normalizeEmbedFields(value)
  const setOne = (idx: number, next: EmbedFieldPair) => {
    const arr = [...fields]
    arr[idx] = next
    onChange(arr)
  }
  const add = () => onChange([...fields, { name: '', value: '', inline: false }])
  const remove = (idx: number) => onChange(fields.filter((_, i) => i !== idx))

  return (
    <div className={`space-y-2 ${disabled ? 'opacity-60 pointer-events-none' : ''}`}>
      {fields.length === 0 && (
        <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-500 dark:bg-dream-bg dark:text-gray-400">
          {t('scheduler.embed_fields_empty')}
        </p>
      )}
      {fields.map((f, idx) => (
        <div
          key={idx}
          className="rounded-2xl border border-pastel-blue/30 bg-white/60 p-2 dark:border-dream-border dark:bg-dream-bg/40"
        >
          <div className="grid min-w-0 grid-cols-1 gap-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]">
            <input
              type="text"
              value={f.name}
              onChange={(e) => setOne(idx, { ...f, name: e.target.value })}
              placeholder={t('scheduler.embed_fields_name_ph')}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <input
              type="text"
              value={f.value}
              onChange={(e) => setOne(idx, { ...f, value: e.target.value })}
              placeholder={t('scheduler.embed_fields_value_ph')}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <button
              type="button"
              onClick={() => remove(idx)}
              disabled={disabled}
              className="flex h-9 w-9 items-center justify-center rounded-2xl text-red-400 transition hover:bg-red-50 disabled:opacity-40 dark:hover:bg-red-500/10"
              aria-label={t('scheduler.embed_fields_remove')}
            >
              <Minus size={14} />
            </button>
          </div>
          <label className="mt-1 inline-flex items-center gap-1 text-[11px] text-gray-500 dark:text-gray-300">
            <input
              type="checkbox"
              checked={!!f.inline}
              onChange={(e) => setOne(idx, { ...f, inline: e.target.checked })}
              disabled={disabled}
              className="h-3.5 w-3.5 accent-pink-500"
            />
            {t('scheduler.embed_fields_inline')}
          </label>
        </div>
      ))}
      <button
        type="button"
        onClick={add}
        disabled={disabled}
        className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:text-gray-200"
      >
        <Plus size={12} /> {t('scheduler.embed_fields_add')}
      </button>
    </div>
  )
}

// ──────────────────────────────────────────────────────────────────────────
// [第3回追加] Color (#RRGGBB) 入力
// ──────────────────────────────────────────────────────────────────────────
export function ColorInput({ field, value, onChange, disabled }: BaseProps) {
  const { t } = useI18n()
  const hex = normalizeHex(value)
  return (
    <div className={`flex items-center gap-2 ${disabled ? 'opacity-60' : ''}`}>
      <input
        type="color"
        value={hex}
        onChange={(e) => onChange(e.target.value.toUpperCase())}
        disabled={disabled}
        className="h-9 w-12 cursor-pointer rounded-2xl border-2 border-pastel-blue/40 bg-white p-1 disabled:cursor-not-allowed dark:border-dream-border dark:bg-dream-surface"
      />
      <input
        type="text"
        value={hex}
        onChange={(e) => {
          const v = e.target.value.trim().toUpperCase()
          if (/^#?[0-9A-F]{0,6}$/.test(v)) {
            onChange(v.startsWith('#') ? v : `#${v}`)
          }
        }}
        placeholder={t(field.placeholder_key) || DISCORD_BRAND_HEX}
        disabled={disabled}
        className={`${INPUT_CLS} font-mono`}
      />
    </div>
  )
}

function normalizeHex(raw: any): string {
  if (typeof raw !== 'string' || !raw.trim()) return DISCORD_BRAND_HEX
  const s = raw.trim()
  if (/^#[0-9A-Fa-f]{6}$/.test(s)) return s.toUpperCase()
  if (/^[0-9A-Fa-f]{6}$/.test(s)) return `#${s.toUpperCase()}`
  return DISCORD_BRAND_HEX
}

/** i18n.t() が「キーそのまま」を返したときに null を返す簡易ヘルパー。 */
function tryTranslate(
  t: (key: string, params?: any) => string,
  key: string,
): string | null {
  const v = t(key)
  if (!v || v === key) return null
  return v
}

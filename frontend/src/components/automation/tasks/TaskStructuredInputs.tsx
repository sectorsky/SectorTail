'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Structured selector, Embed field array (with variable insertion), and color inputs for automation task forms.
 * JA: オートメーションタスクフォーム用の選択肢ドロップダウン、変数挿入対応 Embed フィールド配列、およびカラー入力群。
 */

import { useRef } from 'react'
import { Minus, Plus } from 'lucide-react'

import DiscordPlaceholderInsertButton from '@/components/discord/DiscordPlaceholderInsertButton'
import { useI18n } from '@/contexts/I18nContext'
import { insertTextAtCaret } from '@/lib/discordHelpers'
import { normalizeEmbedFields } from '@/lib/automation/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  EmbedFieldPair,
  AutomationProfileLite,
  TaskFieldDef,
} from '@/lib/automation/taskTypes'

// EN: Discord official brand color kept fixed for external service compatibility.
// JA: Discord 公式ブランドカラー（外部サービス固定色のため HEX を保持）。
export const DISCORD_BRAND_HEX = '#5865F2' // design-allow: discord ブランド色 (外部固定色)

export const INPUT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none transition focus:border-pastel-blue disabled:cursor-not-allowed disabled:opacity-60 dark:border-dream-border dark:bg-dream-surface dark:text-white'

export interface BaseTaskInputProps {
  field: TaskFieldDef
  value: any
  onChange: (next: any) => void
  disabled?: boolean
  onFocusInput?: (el: HTMLInputElement | HTMLTextAreaElement) => void
  inputRef?: (el: HTMLInputElement | HTMLTextAreaElement | null) => void
}

export function tryTranslate(t: (key: string, params?: any) => string, key: string): string | null {
  const v = t(key)
  return !v || v === key ? null : v
}

export function ServerSelectInput({ value, servers, onChange, disabled }: {
  value: string; servers: any[]; onChange: (next: string) => void; disabled?: boolean
}) {
  const { t } = useI18n()
  return (
    <select value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={INPUT_CLS}>
      <option value="">{t('automation.select_server')}</option>
      {servers.map((s: any) => <option key={s.id} value={s.id}>{s.name}</option>)}
    </select>
  )
}

export function BackupProfileSelectInput({ value, backupProfiles, onChange, disabled }: {
  value: string; backupProfiles: any[]; onChange: (next: string) => void; disabled?: boolean
}) {
  const { t } = useI18n()
  return (
    <select value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={INPUT_CLS}>
      <option value="">{t('automation.select_backup_profile')}</option>
      {backupProfiles.map((bp: any) => <option key={bp.id} value={bp.id}>{bp.name}</option>)}
    </select>
  )
}

export function DiscordCredentialSelectInput({ value, credentials, onChange, kindFilter, disabled }: {
  value: string; credentials: DiscordCredentialSetSafe[]; onChange: (next: string) => void; kindFilter?: 'webhook' | 'bot'; disabled?: boolean
}) {
  const { t } = useI18n()
  const filtered = (credentials || []).filter((c) => (!kindFilter || c.kind === kindFilter) && Boolean(c.is_enabled))
  return (
    <select value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={INPUT_CLS}>
      <option value="">{t('automation.task_field_ph.discord_credential')}</option>
      {filtered.map((c) => {
        const scopeLabel = c.scope === 'global' ? t('automation.discord_cred.scope_global') : t('automation.discord_cred.scope_server')
        const chTag = c.has_default_channel_id ? ` · ${t('automation.discord_cred.has_channel_short')}` : ''
        return <option key={c.id} value={c.id}>{c.name} [{scopeLabel}]{chTag}</option>
      })}
      {filtered.length === 0 && <option value="" disabled>{t('automation.discord_cred.empty_options')}</option>}
    </select>
  )
}

export function AutomationProfileSelectInput({ value, profiles, servers, onChange, disabled }: {
  value: string; profiles: AutomationProfileLite[]; servers?: any[]; onChange: (next: string) => void; disabled?: boolean
}) {
  const { t } = useI18n()
  const counts: Record<string, number> = {}
  for (const p of profiles || []) counts[p.name] = (counts[p.name] || 0) + 1
  return (
    <select value={value || ''} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={INPUT_CLS}>
      <option value="">{t('automation.task_field_ph.target_profile_id')}</option>
      {(profiles || []).map((p) => {
        const duplicated = (counts[p.name] || 0) > 1
        const srv = p.server_id ? (servers || []).find((s: any) => s.id === p.server_id) : null
        const ownerTag = duplicated ? (srv ? ` (${srv.name})` : ` (${t('automation.scope_global')})`) : ''
        const disabledTag = p.is_enabled === false ? ` · ${t('automation.disabled_suffix')}` : ''
        return <option key={p.id} value={p.id}>{p.name}{ownerTag}{disabledTag}</option>
      })}
    </select>
  )
}

export function EmbedFieldsInput({
  value,
  onChange,
  disabled,
  enableDiscordPlaceholders = false,
}: BaseTaskInputProps & { enableDiscordPlaceholders?: boolean }) {
  const { t } = useI18n()
  const refs = useRef<Map<string, HTMLInputElement>>(new Map())
  const fields = normalizeEmbedFields(value)
  const setOne = (idx: number, next: EmbedFieldPair) => {
    const arr = [...fields]
    arr[idx] = next
    onChange(arr)
  }
  const add = () => onChange([...fields, { name: '', value: '', inline: false }])
  const remove = (idx: number) => onChange(fields.filter((_, i) => i !== idx))

  const insertAt = (key: string, current: string, token: string, apply: (v: string) => void) => {
    const el = refs.current.get(key) ?? null
    const { nextValue, nextCursor } = insertTextAtCaret(el, current, token)
    apply(nextValue)
    if (el && typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        try {
          el.focus()
          el.setSelectionRange(nextCursor, nextCursor)
        } catch {
          // EN: Ignore focus errors on unmounted inputs.
          // JA: アンマウント済み要素へのフォーカス例外は無視する。
        }
      })
    }
  }

  return (
    <div className={`space-y-2 ${disabled ? 'pointer-events-none opacity-60' : ''}`}>
      {fields.length === 0 && (
        <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-500 dark:bg-dream-bg dark:text-gray-400">
          {t('automation.embed_fields_empty')}
        </p>
      )}
      {fields.map((f, idx) => {
        const nameKey = `name-${idx}`
        const valKey = `val-${idx}`
        return (
          <div key={idx} className="space-y-1.5 rounded-2xl border border-pastel-blue/30 bg-white/60 p-2 dark:border-dream-border dark:bg-dream-bg/40">
            <div className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2">
              <div className="min-w-0">
                {enableDiscordPlaceholders && (
                  <div className="mb-1 flex items-center justify-between gap-1">
                    <span className="truncate text-[10px] font-bold text-gray-500 dark:text-gray-400">{t('automation.embed_fields_name_ph')}</span>
                    <DiscordPlaceholderInsertButton context="automation" fieldLabel={t('automation.embed_fields_name_ph')} disabled={disabled} onInsert={(tok) => insertAt(nameKey, f.name, tok, (n) => setOne(idx, { ...f, name: n }))} />
                  </div>
                )}
                <input ref={(el) => { if (el) refs.current.set(nameKey, el); else refs.current.delete(nameKey) }} type="text" value={f.name} onChange={(e) => setOne(idx, { ...f, name: e.target.value })} placeholder={t('automation.embed_fields_name_ph')} disabled={disabled} className={INPUT_CLS} />
              </div>
              <div className="min-w-0">
                {enableDiscordPlaceholders && (
                  <div className="mb-1 flex items-center justify-between gap-1">
                    <span className="truncate text-[10px] font-bold text-gray-500 dark:text-gray-400">{t('automation.embed_fields_value_ph')}</span>
                    <DiscordPlaceholderInsertButton context="automation" fieldLabel={t('automation.embed_fields_value_ph')} disabled={disabled} onInsert={(tok) => insertAt(valKey, f.value, tok, (v) => setOne(idx, { ...f, value: v }))} />
                  </div>
                )}
                <input ref={(el) => { if (el) refs.current.set(valKey, el); else refs.current.delete(valKey) }} type="text" value={f.value} onChange={(e) => setOne(idx, { ...f, value: e.target.value })} placeholder={t('automation.embed_fields_value_ph')} disabled={disabled} className={INPUT_CLS} />
              </div>
            </div>
            <div className="flex items-center justify-between">
              <label className="inline-flex items-center gap-1 text-[11px] text-gray-500 dark:text-gray-300">
                <input type="checkbox" checked={Boolean(f.inline)} onChange={(e) => setOne(idx, { ...f, inline: e.target.checked })} disabled={disabled} className="h-3.5 w-3.5 accent-pink-500" />
                {t('automation.embed_fields_inline')}
              </label>
              <button type="button" onClick={() => remove(idx)} disabled={disabled} className="flex h-7 w-7 items-center justify-center rounded-xl text-red-400 transition hover:bg-red-50 disabled:opacity-40 dark:hover:bg-red-500/10" aria-label={t('automation.embed_fields_remove')}>
                <Minus size={14} />
              </button>
            </div>
          </div>
        )
      })}
      <button type="button" onClick={add} disabled={disabled} className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:text-gray-200">
        <Plus size={12} /> {t('automation.embed_fields_add')}
      </button>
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

export function ColorInput({ field, value, onChange, disabled }: BaseTaskInputProps) {
  const { t } = useI18n()
  const hex = normalizeHex(value)
  return (
    <div className={`flex items-center gap-2 ${disabled ? 'opacity-60' : ''}`}>
      <input type="color" value={hex} onChange={(e) => onChange(e.target.value.toUpperCase())} disabled={disabled} aria-label={t(field.label_key)} className="h-9 w-11 shrink-0 cursor-pointer rounded-xl border-2 border-pastel-blue/40 bg-white p-0.5 disabled:cursor-not-allowed dark:border-dream-border dark:bg-dream-surface" />
      <input type="text" value={value ?? ''} onChange={(e) => onChange(e.target.value)} placeholder={tryTranslate(t, field.placeholder_key) ?? DISCORD_BRAND_HEX} disabled={disabled} className={`${INPUT_CLS} font-mono`} />
    </div>
  )
}

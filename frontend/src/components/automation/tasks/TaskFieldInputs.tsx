'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Primitive automation task parameter inputs supporting caret-focus callbacks for dynamic placeholder insertion.
 * JA: 動的プレースホルダーのカーソル位置挿入に対応したオートメーションタスク用基本入力コンポーネント群。
 */

import { Minus, Plus } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { normalizeHeaders, normalizeWeekdays } from '@/lib/automation/taskDefinitions'
import type { HeaderPair } from '@/lib/automation/taskTypes'

import { useNumberDraft } from '../useNumberDraft'
import {
  BackupProfileSelectInput,
  BaseTaskInputProps,
  ColorInput,
  DiscordCredentialSelectInput,
  EmbedFieldsInput,
  INPUT_CLS,
  AutomationProfileSelectInput,
  ServerSelectInput,
  tryTranslate,
} from './TaskStructuredInputs'

export {
  BackupProfileSelectInput,
  ColorInput,
  DiscordCredentialSelectInput,
  EmbedFieldsInput,
  INPUT_CLS,
  AutomationProfileSelectInput,
  ServerSelectInput,
}

export function StringInput({
  field,
  value,
  onChange,
  disabled,
  onFocusInput,
  inputRef,
}: BaseTaskInputProps) {
  const { t } = useI18n()
  return (
    <input
      ref={inputRef}
      type="text"
      value={value ?? ''}
      onFocus={(e) => onFocusInput?.(e.currentTarget)}
      onChange={(e) => onChange(e.target.value)}
      placeholder={tryTranslate(t, field.placeholder_key) ?? ''}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function SecretInput({ field, value, onChange, disabled }: BaseTaskInputProps) {
  const { t } = useI18n()
  return (
    <input
      type="password"
      value={value ?? ''}
      onChange={(e) => onChange(e.target.value)}
      placeholder={tryTranslate(t, field.placeholder_key) ?? ''}
      autoComplete="new-password"
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function IntInput({ field, value, onChange, disabled }: BaseTaskInputProps) {
  const { t } = useI18n()
  const parentNum = typeof value === 'number' && Number.isFinite(value) ? value : undefined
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
      placeholder={tryTranslate(t, field.placeholder_key) ?? ''}
      disabled={disabled}
      className={INPUT_CLS}
    />
  )
}

export function BoolInput({ field, value, onChange, disabled }: BaseTaskInputProps) {
  const { t } = useI18n()
  const labelText =
    tryTranslate(t, field.placeholder_key) ?? tryTranslate(t, field.label_key) ?? field.name
  return (
    <label className={`flex items-center gap-2 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3 py-2 dark:border-dream-border dark:bg-dream-surface ${disabled ? 'opacity-60' : ''}`}>
      <input
        type="checkbox"
        checked={Boolean(value)}
        onChange={(e) => onChange(e.target.checked)}
        disabled={disabled}
        className="h-5 w-5 shrink-0 accent-pink-500 disabled:cursor-not-allowed"
      />
      <span className="text-sm text-gray-600 dark:text-gray-300">{labelText}</span>
    </label>
  )
}

export function EnumInput({ field, value, onChange, disabled }: BaseTaskInputProps) {
  const { t } = useI18n()
  const choices = field.choices ?? []
  const current = value ?? choices[0] ?? ''
  return (
    <select value={current} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={INPUT_CLS}>
      {choices.map((c) => (
        <option key={c} value={c}>
          {tryTranslate(t, `automation.enum.${field.name}.${c}`) ?? (c || t('automation.enum.empty_choice'))}
        </option>
      ))}
    </select>
  )
}

export function TextareaInput({
  field,
  value,
  onChange,
  disabled,
  onFocusInput,
  inputRef,
}: BaseTaskInputProps) {
  const { t } = useI18n()
  return (
    <textarea
      ref={inputRef}
      value={value ?? ''}
      onFocus={(e) => onFocusInput?.(e.currentTarget)}
      onChange={(e) => onChange(e.target.value)}
      placeholder={tryTranslate(t, field.placeholder_key) ?? ''}
      rows={3}
      disabled={disabled}
      className={`${INPUT_CLS} font-mono`}
    />
  )
}

export function DateTimeInput({ value, onChange, disabled }: BaseTaskInputProps) {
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

export function TimeInput({ value, onChange, disabled }: BaseTaskInputProps) {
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

export function WeekdaysInput({ value, onChange, disabled }: BaseTaskInputProps) {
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
    <div className={`flex flex-wrap gap-1 ${disabled ? 'pointer-events-none opacity-60' : ''}`}>
      {labels.map((key, idx) => (
        <button
          key={idx}
          type="button"
          onClick={() => toggle(idx)}
          disabled={disabled}
          className={`min-w-0 rounded-2xl border min-h-9 px-3 py-1 text-sm font-bold transition disabled:cursor-not-allowed ${
            has(idx)
              ? 'border-pastel-blue bg-pastel-blue/40 text-gray-800 dark:bg-pastel-blue/30 dark:text-white'
              : 'border-pastel-blue/30 bg-white/60 text-gray-500 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
          }`}
        >
          {t(`automation.weekday.${key}`)}
        </button>
      ))}
    </div>
  )
}

export function HeadersInput({ value, onChange, disabled }: BaseTaskInputProps) {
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
    <div className={`space-y-2 ${disabled ? 'pointer-events-none opacity-60' : ''}`}>
      {pairs.length === 0 && (
        <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-sm text-gray-600 dark:text-gray-300 dark:bg-dream-bg">
          {t('automation.task_headers_empty')}
        </p>
      )}
      {pairs.map((pair, idx) => {
        const sensitive = isSensitive(pair.name)
        return (
          <div key={idx} className="grid min-w-0 grid-cols-1 gap-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]">
            <input
              type="text"
              value={pair.name}
              onChange={(e) => setPair(idx, { ...pair, name: e.target.value })}
              placeholder={t('automation.task_headers_name_ph')}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <input
              type={sensitive ? 'password' : 'text'}
              value={pair.value}
              onChange={(e) => setPair(idx, { ...pair, value: e.target.value })}
              placeholder={t('automation.task_headers_value_ph')}
              autoComplete={sensitive ? 'new-password' : undefined}
              disabled={disabled}
              className={INPUT_CLS}
            />
            <button
              type="button"
              onClick={() => remove(idx)}
              disabled={disabled}
              className="flex h-9 w-9 items-center justify-center rounded-2xl text-red-400 transition hover:bg-red-50 disabled:opacity-40 dark:hover:bg-red-500/10"
              aria-label={t('automation.task_headers_remove')}
            >
              <Minus size={16} />
            </button>
          </div>
        )
      })}
      <button
        type="button"
        onClick={add}
        disabled={disabled}
        className="flex items-center gap-1 rounded-2xl border border-pastel-blue/30 min-h-9 px-3 py-1 text-sm font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:text-gray-200"
      >
        <Plus size={16} /> {t('automation.task_headers_add')}
      </button>
    </div>
  )
}

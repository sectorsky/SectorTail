'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Input for one setting that starts from .env. A changed setting is marked and can return to its initial value.
 * JA: .env を初期値とする設定 1 件の入力欄。変更した設定には印を付け、初期値に戻せるようにする。
 */
import { RotateCcw } from 'lucide-react'
import { Setting } from '@/components/server/settings/SettingFocus'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import PasswordInput from '@/components/ui/PasswordInput'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useRuntimeSettings } from '@/hooks/useRuntimeSettings'
import { DURATION_PRESETS, describeValue, formatAmount, SETTING_UNITS, toDisplayed, toStored, type RuntimeSetting, type SettingValue } from '@/lib/runtimeSettings'
import { translateKeySafe } from '@/lib/utils'

interface InputProps {
  setting: RuntimeSetting
  shown: SettingValue
  disabled: boolean
  onChange: (value: SettingValue) => void
  onReset: () => void
}

function SelectInput({ setting, shown, disabled, onChange, onReset }: InputProps) {
  const { t } = useI18n()
  const presets = DURATION_PRESETS[setting.name]?.map((item) => item.value) ?? setting.choices
  // EN: A value from .env may not be among the choices. Choosing it means returning to the initial value.
  // JA: .env の値が選択肢にないことがある。それを選んだ場合は、初期値に戻すことを意味する。
  const options = Array.from(new Set<SettingValue>([...presets, setting.initial, setting.value]))
  return (
    <select
      value={String(shown)}
      disabled={disabled}
      onChange={(event) => {
        const chosen = options.find((option) => String(option) === event.target.value)!
        if (chosen === setting.initial) onReset()
        else onChange(chosen)
      }}
      className={INPUT_CLASS}
    >
      {options.map((option) => <option key={String(option)} value={String(option)}>{describeValue(setting, option, t)}</option>)}
    </select>
  )
}

function AmountInput({ setting, shown, disabled, onChange }: InputProps) {
  const { t } = useI18n()
  const unit = SETTING_UNITS[setting.name]
  return (
    <span className="flex items-center gap-2.5">
      <NumberInput
        value={toDisplayed(setting.name, shown)}
        min={toDisplayed(setting.name, setting.minimum ?? 0)}
        max={toDisplayed(setting.name, setting.maximum ?? 0)}
        fallback={toDisplayed(setting.name, setting.initial)}
        disabled={disabled}
        // EN: Leaving the field reports the displayed amount, which may be rounded. Keep the exact value then.
        // JA: 欄から離れると、丸めた表示上の値が渡される。その場合は正確な値を保つ。
        onCommit={(next) => { if (next !== toDisplayed(setting.name, shown)) onChange(toStored(setting.name, next)) }}
      />
      {unit && <span className="shrink-0 text-sm font-bold text-gray-700 dark:text-gray-200">{t(`runtime_settings.units.${unit.key}`)}</span>}
    </span>
  )
}

function PlainInput({ setting, shown, disabled, onChange }: InputProps) {
  const { t } = useI18n()
  if (setting.kind === 'secret') {
    return (
      <PasswordInput
        autoComplete="new-password"
        value={String(shown)}
        disabled={disabled}
        placeholder={setting.value ? t('runtime_settings.secret_registered', { value: String(setting.value) }) : t('runtime_settings.secret_missing')}
        onChange={(event) => onChange(event.target.value)}
        className={INPUT_CLASS}
      />
    )
  }
  return <input type="text" value={String(shown)} disabled={disabled} maxLength={64} onChange={(event) => onChange(event.target.value)} className={INPUT_CLASS} />
}

export default function RuntimeSettingField({ name }: { name: string }) {
  const { t } = useI18n()
  const { find, draftOf, canEdit, setValue, resetValue } = useRuntimeSettings()
  const setting = find(name)
  if (!setting) return null

  const draft = draftOf(name)
  const secret = setting.kind === 'secret'
  const current = secret ? '' : setting.value
  const shown = draft === undefined ? current : draft === 'reset' ? (secret ? '' : setting.initial) : draft.value
  const changed = draft === undefined ? setting.changed : draft !== 'reset'
  const disabled = !canEdit(setting)

  const label = (
    <>
      {t(`runtime_settings.fields.${name}.label`)}
      {changed && <span className="rounded-full bg-pastel-pink/60 px-2.5 py-0.5 text-xs font-bold text-gray-800 dark:bg-dream-neon-pink/25 dark:text-white">{t('runtime_settings.changed')}</span>}
    </>
  )
  const range = setting.kind === 'int' && !DURATION_PRESETS[name]
    ? t('runtime_settings.range', { min: formatAmount(name, setting.minimum ?? 0), max: formatAmount(name, setting.maximum ?? 0) })
    : ''
  const hint = [translateKeySafe(t, `runtime_settings.fields.${name}.hint`, ''), range].join('')
  const inputProps: InputProps = { setting, shown, disabled, onChange: (value) => setValue(name, value), onReset: () => resetValue(name) }
  const Input = setting.kind === 'choice' || DURATION_PRESETS[name] ? SelectInput : setting.kind === 'int' ? AmountInput : PlainInput

  const initialText = secret && !setting.initial
    ? t('runtime_settings.initial_none')
    : t(setting.initial_from_env ? 'runtime_settings.initial_env' : 'runtime_settings.initial_default', { value: describeValue(setting, setting.initial, t) })

  return (
    <Setting id={name}>
      {setting.kind === 'bool'
        ? <Switch checked={Boolean(shown)} disabled={disabled} onChange={inputProps.onChange} label={<span className="flex flex-wrap items-center gap-1.5">{label}</span>} description={hint} />
        : <Field label={label} hint={hint}><Input {...inputProps} /></Field>}
      {changed && (
        <p className="mt-1 flex flex-wrap items-center gap-x-3 text-sm text-gray-600 dark:text-gray-300">
          <span className="min-w-0 break-all">{initialText}</span>
          {!disabled && (
            <button type="button" onClick={() => resetValue(name)} className="inline-flex min-h-10 items-center gap-1.5 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
              <RotateCcw size={15} aria-hidden="true" /> {t(secret && !setting.initial ? 'runtime_settings.remove_secret' : 'runtime_settings.reset')}
            </button>
          )}
        </p>
      )}
    </Setting>
  )
}

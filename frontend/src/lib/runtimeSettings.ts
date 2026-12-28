// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Types and display units of the settings that start from .env and can be changed in the app.
 * JA: .env を初期値とし、アプリ上で変更できる設定の型と表示の単位。
 */

export type SettingValue = string | number | boolean

export interface RuntimeSetting {
  name: string
  kind: 'int' | 'bool' | 'text' | 'choice' | 'secret'
  value: SettingValue
  initial: SettingValue
  initial_from_env: boolean
  changed: boolean
  protected: boolean
  minimum: number | null
  maximum: number | null
  choices: string[]
}

/** EN: An unsaved edit: a new value, or a return to the initial value. JA: 未保存の編集。新しい値か、初期値へ戻す指定。 */
export type SettingDraft = { value: SettingValue } | 'reset'

interface Unit {
  /** EN: Stored amount per displayed unit. JA: 表示の 1 単位に当たる保存上の量。 */
  factor: number
  key: string
}

const MIB = 1024 * 1024
const seconds: Unit = { factor: 1, key: 'seconds' }
const minutes: Unit = { factor: 1, key: 'minutes' }
const days: Unit = { factor: 1, key: 'days' }

export const SETTING_UNITS: Record<string, Unit> = {
  BACKUP_MAX_COUNT: { factor: 1, key: 'backups' },
  BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS: seconds,
  METRICS_INTERVAL_SECONDS: seconds,
  METRICS_RETENTION_DAYS: days,
  IMPORT_CHUNK_SIZE_BYTES: { factor: MIB, key: 'megabytes' },
  IMPORT_MAX_EXTRACT_BYTES: { factor: 1024 * MIB, key: 'gigabytes' },
  IMPORT_MAX_COMPRESSION_RATIO: { factor: 1, key: 'times' },
  IMPORT_MAX_ENTRIES: { factor: 1, key: 'files' },
  IMPORT_DECLARE_TOLERANCE_PERCENT: { factor: 1, key: 'percent' },
  IMPORT_INTERRUPT_MINUTES: minutes,
  IMPORT_COMPLETED_RETENTION_DAYS: days,
  IMPORT_GC_INTERVAL_SECONDS: seconds,
  IMPORT_PORT_SCAN_LIMIT: { factor: 1, key: 'ports' },
  SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS: seconds,
  SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS: seconds,
  SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS: seconds,
  UPDATE_CHECK_CACHE_TTL: { factor: 60, key: 'minutes' },
  UPDATE_MAX_ZIP_SIZE_MB: { factor: 1, key: 'megabytes' },
  GRANT_EXPIRY_CHECK_INTERVAL_SECONDS: seconds,
  GRANT_EXPIRY_NOTIFY_MINUTES: minutes,
  JWT_EXPIRE_MINUTES: minutes,
  HSTS_MAX_AGE: seconds,
}

/** EN: Durations offered as a list, since nobody thinks of a month in minutes. JA: 一覧から選ぶ期間。1 か月を分で考える人はいないため。 */
export const DURATION_PRESETS: Record<string, { value: number; key: string }[]> = {
  JWT_EXPIRE_MINUTES: [
    { value: 60, key: 'hour_1' },
    { value: 480, key: 'hours_8' },
    { value: 1440, key: 'day_1' },
    { value: 10080, key: 'days_7' },
    { value: 43200, key: 'days_30' },
  ],
  HSTS_MAX_AGE: [
    { value: 0, key: 'forget' },
    { value: 86400, key: 'day_1' },
    { value: 2592000, key: 'days_30' },
    { value: 31536000, key: 'year_1' },
    { value: 63072000, key: 'years_2' },
  ],
}

type Translate = (key: string, params?: Record<string, string | number>) => string

export const toDisplayed = (name: string, value: SettingValue): number =>
  Math.round((Number(value) / (SETTING_UNITS[name]?.factor ?? 1)) * 100) / 100

export const toStored = (name: string, displayed: number): number => Math.round(displayed * (SETTING_UNITS[name]?.factor ?? 1))

/** EN: Grouped digits for amounts, but not for port numbers, which have no unit. JA: 量は桁を区切り、単位のないポート番号は区切らない。 */
export const formatAmount = (name: string, value: SettingValue): string =>
  SETTING_UNITS[name] ? toDisplayed(name, value).toLocaleString() : String(value)

/** EN: A value as people read it, with its unit. JA: 単位を付けた、読みやすい形の値。 */
export function describeValue(setting: RuntimeSetting, value: SettingValue, t: Translate): string {
  if (setting.kind === 'bool') return t(value ? 'runtime_settings.on' : 'runtime_settings.off')
  if (setting.kind === 'choice') return setting.choices.includes(String(value)) ? t(`runtime_settings.fields.${setting.name}.option_${String(value).replaceAll('.', '_')}`) : String(value)
  if (setting.kind !== 'int') return String(value)
  const preset = DURATION_PRESETS[setting.name]?.find((item) => item.value === value)
  if (preset) return t(`runtime_settings.durations.${preset.key}`)
  const unit = SETTING_UNITS[setting.name]
  return unit ? t(`runtime_settings.amounts.${unit.key}`, { count: formatAmount(setting.name, value) }) : String(value)
}

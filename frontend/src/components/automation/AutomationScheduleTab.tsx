'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Schedule tab configuring cron expressions, recurring intervals, one-time triggers, and timezones.
 * JA: Cron 式、繰り返し間隔、1回のみ実行、およびタイムゾーンを設定するスケジュールタブ。
 */

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import CronBuilder from './cron/CronBuilder'
import TimezonePicker from '@/components/TimezonePicker'
import Tooltip from '@/components/Tooltip'
import { useNumberDraft } from './useNumberDraft'
import {
  datetimeLocalToIso,
  isoToDatetimeLocal,
  reencodeIsoForTimezone,
  resolveEffectiveTimezone,
  type CronPresetDef,
  type ScheduleKindDef,
  type ScheduleTrigger,
} from '@/lib/automation'

interface Props {
  schedule: ScheduleTrigger
  presets: CronPresetDef[]
  scheduleKinds?: ScheduleKindDef[]
  onChange: (next: ScheduleTrigger) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/**
 * EN: Renders field label paired with an accessible tooltip.
 * JA: アクセシブルなツールチップを備えた項目ラベルを描画する。
 */
function FieldLabel({ text, tip }: { text: string; tip?: string }) {
  return (
    <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
      <span>{text}</span>
      <Tooltip text={tip || ''} />
    </label>
  )
}

const DEFAULT_KINDS: ScheduleKindDef[] = [
  { id: 'cron', label_key: 'automation.kind.cron', description_key: 'automation.kind_desc.cron' },
  { id: 'interval', label_key: 'automation.kind.interval', description_key: 'automation.kind_desc.interval' },
  { id: 'once', label_key: 'automation.kind.once', description_key: 'automation.kind_desc.once' },
  { id: 'manual', label_key: 'automation.kind.manual', description_key: 'automation.kind_desc.manual' },
]

const INTERVAL_PRESETS: readonly { key: string; seconds: number }[] = [
  { key: '1m', seconds: 60 },
  { key: '5m', seconds: 300 },
  { key: '15m', seconds: 900 },
  { key: '30m', seconds: 1800 },
  { key: '1h', seconds: 3600 },
  { key: '6h', seconds: 21600 },
]

export default function AutomationScheduleTab({ schedule, presets, scheduleKinds, onChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const kinds = scheduleKinds && scheduleKinds.length ? scheduleKinds : DEFAULT_KINDS
  const setSched = (patch: Partial<ScheduleTrigger>) => onChange({ ...schedule, ...patch })

  const currentKindDef = kinds.find((k) => k.id === schedule.kind)
  const kindHelp = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''

  // EN: Fallback to application timezone when schedule.timezone is empty.
  // JA: schedule.timezone が未指定の場合はアプリケーション共通タイムゾーンを使用する。
  const effectiveTz = resolveEffectiveTimezone(schedule.timezone, globalTz)

  const runAtLocal = isoToDatetimeLocal(schedule.run_at, effectiveTz)

  const handleRunAtChange = (value: string) =>
    setSched({ run_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })

  const handleTimezoneChange = (newTz: string) => {
    const oldEffective = effectiveTz
    const newEffective = resolveEffectiveTimezone(newTz, globalTz)
    const patch: Partial<ScheduleTrigger> = { timezone: newTz }
    if (oldEffective !== newEffective) {
      if (schedule.kind === 'once' && schedule.run_at) {
        patch.run_at = reencodeIsoForTimezone(schedule.run_at, oldEffective, newEffective)
      }
    }
    setSched(patch)
  }

  // EN: Always mount numeric draft hooks unconditionally per React Rules of Hooks.
  // JA: React Hooks の呼び出し順序を保つため数値ドラフトフックは常時初期化する。
  const intervalDraft = useNumberDraft({ value: schedule.interval_seconds, onChange: (n) => setSched({ interval_seconds: n }), min: 1 })
  const jitterDraft = useNumberDraft({ value: schedule.jitter_seconds, onChange: (n) => setSched({ jitter_seconds: n }), min: 0 })

  return (
    <div className="space-y-3">
      <div>
        <FieldLabel text={t('automation.schedule_kind')} tip={t('automation.schedule_kind_help')} />
        <select
          value={schedule.kind}
          onChange={(e) => setSched({ kind: e.target.value as ScheduleTrigger['kind'] })}
          className={INPUT_CLS}
        >
          {kinds.map((k) => <option key={k.id} value={k.id}>{t(k.label_key)}</option>)}
        </select>
        {kindHelp && <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{kindHelp}</p>}
      </div>

      {schedule.kind === 'cron' && (
        <CronBuilder
          cron={schedule.cron}
          seconds={schedule.seconds}
          year={schedule.year}
          timezone={schedule.timezone}
          fields={schedule.builder_state?.fields}
          mode={schedule.builder_state?.mode || 'easy'}
          presetId={schedule.builder_state?.preset}
          presets={presets}
          onChange={(next) =>
            setSched({
              cron: next.cron,
              seconds: next.seconds,
              year: next.year,
              timezone: next.timezone,
              builder_state: { fields: next.fields, mode: next.mode, preset: next.presetId },
            })
          }
        />
      )}

      {schedule.kind === 'interval' && (
        <div className="space-y-2">
          <FieldLabel text={t('automation.interval_seconds')} tip={t('automation.interval_seconds_help')} />
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('automation.interval_presets_label')}:
            </span>
            {INTERVAL_PRESETS.map((preset) => {
              const active = Number(schedule.interval_seconds) === preset.seconds
              return (
                <button
                  key={preset.key}
                  type="button"
                  onClick={() => setSched({ interval_seconds: preset.seconds })}
                  className={`rounded-xl border px-2.5 py-1 text-xs font-bold transition ${
                    active
                      ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:border-dream-neon-pink dark:bg-dream-neon-pink/20 dark:text-white'
                      : 'border-pastel-blue/30 bg-white/70 text-gray-600 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                  }`}
                >
                  {t(`automation.interval_preset.${preset.key}`)}
                </button>
              )
            })}
          </div>
          <input
            type="number"
            inputMode="numeric"
            min={1}
            value={intervalDraft.text}
            onChange={(e) => intervalDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="60"
          />
          {intervalDraft.isEmpty && (
            <p className="mt-1 text-xs text-amber-500 dark:text-amber-400">{t('automation.interval_seconds_required_hint')}</p>
          )}
        </div>
      )}

      {schedule.kind === 'once' && (
        <div>
          <FieldLabel text={t('automation.run_at')} tip={t('automation.run_at_help')} />
          <input type="datetime-local" value={runAtLocal} onChange={(e) => handleRunAtChange(e.target.value)} className={INPUT_CLS} />
          <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{t('automation.run_at_tz_hint', { tz: effectiveTz })}</p>
        </div>
      )}

      <TimezonePicker
        value={schedule.timezone}
        onChange={handleTimezoneChange}
        label={t('automation.timezone_label')}
        helperText={t('automation.timezone_help')}
      />

      {(schedule.kind === 'cron' || schedule.kind === 'interval' || schedule.kind === 'once') && (
        <div className="max-w-xs">
          <FieldLabel text={t('automation.jitter_seconds')} tip={t('automation.jitter_seconds_help')} />
          <input
            type="number"
            inputMode="numeric"
            min={0}
            value={jitterDraft.text}
            onChange={(e) => jitterDraft.setText(e.target.value)}
            className={INPUT_CLS}
            placeholder="0"
          />
          <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{t('automation.jitter_seconds_help_short')}</p>
        </div>
      )}
    </div>
  )
}

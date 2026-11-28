'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Schedule tab configuring cron expressions, recurring intervals, one-time triggers, and timezones.
 * JA: Cron 式、繰り返し間隔、1回のみ実行、およびタイムゾーンを設定するスケジュールタブ。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight, SlidersHorizontal } from 'lucide-react'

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
  type NormalizedProfileConfig,
  type ScheduleKindDef,
} from '@/lib/scheduler'

interface Props {
  config: NormalizedProfileConfig
  presets: CronPresetDef[]
  scheduleKinds?: ScheduleKindDef[]
  onChange: (next: Partial<NormalizedProfileConfig>) => void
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
  { id: 'cron', label_key: 'scheduler.kind.cron', description_key: 'scheduler.kind_desc.cron' },
  { id: 'interval', label_key: 'scheduler.kind.interval', description_key: 'scheduler.kind_desc.interval' },
  { id: 'once', label_key: 'scheduler.kind.once', description_key: 'scheduler.kind_desc.once' },
  { id: 'manual', label_key: 'scheduler.kind.manual', description_key: 'scheduler.kind_desc.manual' },
]

const INTERVAL_PRESETS: readonly { key: string; seconds: number }[] = [
  { key: '1m', seconds: 60 },
  { key: '5m', seconds: 300 },
  { key: '15m', seconds: 900 },
  { key: '30m', seconds: 1800 },
  { key: '1h', seconds: 3600 },
  { key: '6h', seconds: 21600 },
]

export default function SchedulerScheduleTab({ config, presets, scheduleKinds, onChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const kinds = scheduleKinds && scheduleKinds.length ? scheduleKinds : DEFAULT_KINDS
  const setSched = (patch: any) => onChange({ schedule: { ...config.schedule, ...patch } })

  const currentKindDef = kinds.find((k) => k.id === config.schedule.kind)
  const kindHelp = currentKindDef?.description_key ? t(currentKindDef.description_key) : ''

  // EN: Fallback to application timezone when schedule.timezone is empty.
  // JA: schedule.timezone が未指定の場合はアプリケーション共通タイムゾーンを使用する。
  const effectiveTz = resolveEffectiveTimezone(config.schedule.timezone, globalTz)

  const runAtLocal = isoToDatetimeLocal(config.schedule.run_at, effectiveTz)
  const startAtLocal = isoToDatetimeLocal(config.schedule.start_at, effectiveTz)
  const endAtLocal = isoToDatetimeLocal(config.schedule.end_at, effectiveTz)

  const handleRunAtChange = (value: string) =>
    setSched({ run_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  const handleStartAtChange = (value: string) =>
    setSched({ start_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })
  const handleEndAtChange = (value: string) =>
    setSched({ end_at: value ? datetimeLocalToIso(value, effectiveTz) : '' })

  const handleTimezoneChange = (newTz: string) => {
    const oldEffective = effectiveTz
    const newEffective = resolveEffectiveTimezone(newTz, globalTz)
    const patch: any = { timezone: newTz }
    if (oldEffective !== newEffective) {
      if (config.schedule.kind === 'once' && config.schedule.run_at) {
        patch.run_at = reencodeIsoForTimezone(config.schedule.run_at, oldEffective, newEffective)
      }
      if (config.schedule.start_at) {
        patch.start_at = reencodeIsoForTimezone(config.schedule.start_at, oldEffective, newEffective)
      }
      if (config.schedule.end_at) {
        patch.end_at = reencodeIsoForTimezone(config.schedule.end_at, oldEffective, newEffective)
      }
    }
    setSched(patch)
  }

  // EN: Always mount numeric draft hooks unconditionally per React Rules of Hooks.
  // JA: React Hooks の呼び出し順序を保つため数値ドラフトフックは常時初期化する。
  const intervalDraft = useNumberDraft({ value: config.schedule.interval_seconds, onChange: (n) => setSched({ interval_seconds: n }), min: 1 })
  const delayDraft = useNumberDraft({ value: config.schedule.delay_seconds, onChange: (n) => setSched({ delay_seconds: n }), min: 0 })
  const jitterDraft = useNumberDraft({ value: config.schedule.jitter_seconds, onChange: (n) => setSched({ jitter_seconds: n }), min: 0 })
  const [showAdvancedTiming, setShowAdvancedTiming] = useState<boolean>(
    () => Boolean(
      config.schedule.delay_seconds || config.schedule.jitter_seconds ||
      config.schedule.start_at || config.schedule.end_at ||
      config.schedule.time_window_start || config.schedule.time_window_end,
    ),
  )

  return (
    <div className="space-y-3">
      <div>
        <FieldLabel text={t('scheduler.schedule_kind')} tip={t('scheduler.schedule_kind_help')} />
        <select
          value={config.schedule.kind}
          onChange={(e) => setSched({ kind: e.target.value as any })}
          className={INPUT_CLS}
        >
          {kinds.map((k) => <option key={k.id} value={k.id}>{t(k.label_key)}</option>)}
        </select>
        {kindHelp && <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{kindHelp}</p>}
      </div>

      {config.schedule.kind === 'cron' && (
        <CronBuilder
          cron={config.schedule.cron}
          seconds={config.schedule.seconds}
          year={config.schedule.year}
          timezone={config.schedule.timezone}
          fields={config.schedule.builder_state?.fields}
          mode={config.schedule.builder_state?.mode || 'easy'}
          presetId={config.schedule.builder_state?.preset}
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

      {config.schedule.kind === 'interval' && (
        <div className="space-y-2">
          <FieldLabel text={t('scheduler.interval_seconds')} tip={t('scheduler.interval_seconds_help')} />
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('scheduler.interval_presets_label')}:
            </span>
            {INTERVAL_PRESETS.map((preset) => {
              const active = Number(config.schedule.interval_seconds) === preset.seconds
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
                  {t(`scheduler.interval_preset.${preset.key}`)}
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
            <p className="mt-1 text-xs text-amber-500 dark:text-amber-400">{t('scheduler.interval_seconds_required_hint')}</p>
          )}
        </div>
      )}

      {config.schedule.kind === 'once' && (
        <div>
          <FieldLabel text={t('scheduler.run_at')} tip={t('scheduler.run_at_help')} />
          <input type="datetime-local" value={runAtLocal} onChange={(e) => handleRunAtChange(e.target.value)} className={INPUT_CLS} />
          <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{t('scheduler.run_at_tz_hint', { tz: effectiveTz })}</p>
        </div>
      )}

      <TimezonePicker
        value={config.schedule.timezone}
        onChange={handleTimezoneChange}
        label={t('scheduler.timezone_label')}
        helperText={t('scheduler.timezone_help')}
      />

      {/* EN: Collapsible timing options (delay, jitter, active window, and schedule bounds).
          JA: 遅延・ジッター・実行可能期間・時間帯ウィンドウをまとめる折りたたみ詳細セクション。 */}
      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-surface/40 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowAdvancedTiming((v) => !v)}
          className="w-full px-4 py-2.5 flex items-center justify-between text-xs font-black text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/10 transition-colors"
        >
          <span className="flex items-center gap-1.5">
            <SlidersHorizontal size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('scheduler.advanced_timing_toggle')}</span>
          </span>
          {showAdvancedTiming ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
        </button>

        {showAdvancedTiming && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border space-y-3">
            <div className="grid gap-2 md:grid-cols-2">
              <div>
                <FieldLabel text={t('scheduler.delay_seconds')} tip={t('scheduler.delay_seconds_help')} />
                <input
                  type="number"
                  inputMode="numeric"
                  min={0}
                  value={delayDraft.text}
                  onChange={(e) => delayDraft.setText(e.target.value)}
                  className={INPUT_CLS}
                  placeholder="0"
                />
                <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{t('scheduler.delay_seconds_help_short')}</p>
              </div>
              <div>
                <FieldLabel text={t('scheduler.jitter_seconds')} tip={t('scheduler.jitter_seconds_help')} />
                <input
                  type="number"
                  inputMode="numeric"
                  min={0}
                  value={jitterDraft.text}
                  onChange={(e) => jitterDraft.setText(e.target.value)}
                  className={INPUT_CLS}
                  placeholder="0"
                />
                <p className="mt-1 text-xs text-gray-400 dark:text-gray-400">{t('scheduler.jitter_seconds_help_short')}</p>
              </div>
            </div>

            <div className="grid gap-2 md:grid-cols-2">
              <div>
                <FieldLabel text={t('scheduler.start_at')} tip={t('scheduler.start_at_help')} />
                <input type="datetime-local" value={startAtLocal} onChange={(e) => handleStartAtChange(e.target.value)} className={INPUT_CLS} />
              </div>
              <div>
                <FieldLabel text={t('scheduler.end_at')} tip={t('scheduler.end_at_help')} />
                <input type="datetime-local" value={endAtLocal} onChange={(e) => handleEndAtChange(e.target.value)} className={INPUT_CLS} />
              </div>
              <div>
                <FieldLabel text={t('scheduler.time_window_start')} tip={t('scheduler.time_window_help')} />
                <input type="time" value={config.schedule.time_window_start || ''} onChange={(e) => setSched({ time_window_start: e.target.value })} className={INPUT_CLS} />
              </div>
              <div>
                <FieldLabel text={t('scheduler.time_window_end')} tip={t('scheduler.time_window_help')} />
                <input type="time" value={config.schedule.time_window_end || ''} onChange={(e) => setSched({ time_window_end: e.target.value })} className={INPUT_CLS} />
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

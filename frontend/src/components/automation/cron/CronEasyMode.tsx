'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cron easy mode editor configuring recurring schedules via daily, weekly, or monthly presets.
 * JA: 毎日、毎週、毎月などのプリセットを軸に定期スケジュールを構築する Cron 簡単指定エディター。
 */

import { useEffect, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { CronPresetDef } from '@/lib/automation'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  presets: CronPresetDef[]
  cron: string
  onChange: (cron: string, presetId?: string) => void
  selectedPresetId?: string
}

function parseInitialEasyState(cron: string, presets: CronPresetDef[], selectedPresetId?: string) {
  const matchedPreset = presets.find((p) => p.cron === cron)
  const parts = (cron || '0 3 * * *').trim().split(/\s+/)
  const minuteVal = /^\d+$/.test(parts[0] || '') ? Math.min(59, Math.max(0, Number(parts[0]))) : 0
  const hourVal = /^\d+$/.test(parts[1] || '') ? Math.min(23, Math.max(0, Number(parts[1]))) : 3
  const domPart = (parts[2] || '*').trim()
  const dowPart = (parts[4] || '*').trim()

  const dayVal = /^\d+$/.test(domPart) ? Math.min(31, Math.max(1, Number(domPart))) : 1
  const weekdaysVal =
    dowPart !== '*' && dowPart !== '?'
      ? Array.from(
          new Set(
            dowPart
              .split(',')
              .map((tok) => {
                const n = Number(tok.trim())
                return Number.isInteger(n) ? (n % 7) : -1
              })
              .filter((d) => d >= 0 && d <= 6),
          ),
        )
      : []

  const inferredMode: 'daily' | 'weekly' | 'monthly' =
    domPart !== '*' && domPart !== '?'
      ? 'monthly'
      : weekdaysVal.length > 0
        ? 'weekly'
        : 'daily'

  return {
    hour: hourVal,
    minute: minuteVal,
    weekdays: weekdaysVal,
    dayOfMonth: dayVal,
    bucket: matchedPreset?.id || selectedPresetId || `custom_${inferredMode}`,
    customKind: inferredMode,
  }
}

export default function CronEasyMode({ presets, cron, onChange, selectedPresetId }: Props) {
  const { t } = useI18n()
  const initial = parseInitialEasyState(cron, presets, selectedPresetId)
  const [hour, setHour] = useState<number>(initial.hour)
  const [minute, setMinute] = useState<number>(initial.minute)
  const [weekdays, setWeekdays] = useState<number[]>(initial.weekdays)
  const [dayOfMonth, setDayOfMonth] = useState<number>(initial.dayOfMonth)
  const [bucket, setBucket] = useState<string>(initial.bucket)
  const [customKind, setCustomKind] = useState<'daily' | 'weekly' | 'monthly'>(initial.customKind)

  useEffect(() => {
    const parsed = parseInitialEasyState(cron, presets, selectedPresetId)
    setHour(parsed.hour)
    setMinute(parsed.minute)
    setWeekdays(parsed.weekdays)
    setDayOfMonth(parsed.dayOfMonth)
    setBucket(parsed.bucket)
    setCustomKind(parsed.customKind)
  }, [cron, presets, selectedPresetId])

  const emitCustom = (
    kind: 'daily' | 'weekly' | 'monthly',
    h: number,
    m: number,
    days: number[],
    dom: number,
  ) => {
    if (!Number.isFinite(h) || !Number.isFinite(m)) return
    setCustomKind(kind)
    if (kind === 'weekly' && days.length > 0) {
      setBucket('custom_weekly')
      onChange(`${m} ${h} * * ${days.join(',')}`, 'custom_weekly')
      return
    }
    if (kind === 'monthly' && Number.isFinite(dom)) {
      setBucket('custom_monthly')
      onChange(`${m} ${h} ${dom} * *`, 'custom_monthly')
      return
    }
    setBucket('custom_daily')
    onChange(`${m} ${h} * * *`, 'custom_daily')
  }

  const apply = (presetId: string) => {
    setBucket(presetId)
    const preset = presets.find((p) => p.id === presetId)
    if (preset) onChange(preset.cron, presetId)
  }

  const handleHourChange = (nextHour: number) => {
    setHour(nextHour)
    emitCustom(customKind, nextHour, minute, weekdays, dayOfMonth)
  }

  const handleMinuteChange = (nextMinute: number) => {
    setMinute(nextMinute)
    emitCustom(customKind, hour, nextMinute, weekdays, dayOfMonth)
  }

  const handleToggleWeekday = (d: number) => {
    const nextDays = weekdays.includes(d) ? weekdays.filter((x) => x !== d) : [...weekdays, d]
    setWeekdays(nextDays)
    if (nextDays.length > 0) {
      emitCustom('weekly', hour, minute, nextDays, dayOfMonth)
    } else {
      emitCustom('daily', hour, minute, [], dayOfMonth)
    }
  }

  const handleDayOfMonthChange = (nextDom: number) => {
    setDayOfMonth(nextDom)
    emitCustom('monthly', hour, minute, weekdays, nextDom)
  }

  const switchFrequency = (kind: 'daily' | 'weekly' | 'monthly') => {
    if (kind === 'daily') {
      emitCustom('daily', hour, minute, [], dayOfMonth)
      return
    }
    if (kind === 'weekly') {
      const nextDays = weekdays.length > 0 ? weekdays : [1]
      setWeekdays(nextDays)
      emitCustom('weekly', hour, minute, nextDays, dayOfMonth)
      return
    }
    emitCustom('monthly', hour, minute, [], dayOfMonth)
  }

  const NUM_INPUT_CLS =
    'w-20 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-sm dark:border-dream-border dark:bg-dream-surface dark:text-white'

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
        {presets.map((preset) => (
          <button
            key={preset.id}
            type="button"
            onClick={() => apply(preset.id)}
            className={`rounded-2xl border min-h-11 px-4 py-2 text-sm font-bold transition ${
              bucket === preset.id && cron === preset.cron
                ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:bg-dream-bg dark:text-white'
                : 'border-pastel-blue/30 bg-white/60 text-gray-600 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
            }`}
          >
            {t(preset.label_key)}
          </button>
        ))}
      </div>

      <div className="space-y-3 rounded-2xl border border-pastel-blue/30 bg-white/60 p-3 dark:border-dream-border dark:bg-dream-bg/60">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-bold text-gray-700 dark:text-gray-100">
            {t('automation.easy.custom_title')}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {(['daily', 'weekly', 'monthly'] as const).map((freq) => (
              <button
                key={freq}
                type="button"
                onClick={() => switchFrequency(freq)}
                className={`rounded-xl border min-h-9 px-3 py-1 text-sm font-bold transition ${
                  customKind === freq
                    ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:border-dream-neon-pink dark:bg-dream-neon-pink/20 dark:text-white'
                    : 'border-pastel-blue/30 bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
                }`}
              >
                {t(`automation.easy.freq_${freq}`)}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-sm text-gray-600 dark:text-gray-300">{t('automation.easy.hour')}</label>
          {/* EN: Draft-tolerant numeric input for hour field syncing immediately on valid input. / JA: 入力確定ごとに即時同期される「時」数値入力欄。 */}
          <NumberDraftInput
            value={hour}
            onChange={handleHourChange}
            min={0}
            max={23}
            className={NUM_INPUT_CLS}
            ariaLabel={t('automation.easy.hour')}
          />
          <label className="text-sm text-gray-600 dark:text-gray-300">{t('automation.easy.minute')}</label>
          <NumberDraftInput
            value={minute}
            onChange={handleMinuteChange}
            min={0}
            max={59}
            className={NUM_INPUT_CLS}
            ariaLabel={t('automation.easy.minute')}
          />
        </div>
        {customKind === 'weekly' && (
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-sm text-gray-600 dark:text-gray-300">{t('automation.easy.weekly')}</label>
            {[1, 2, 3, 4, 5, 6, 0].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => handleToggleWeekday(d)}
                className={`rounded-xl border min-h-9 px-3 py-1 text-sm font-bold transition ${
                  weekdays.includes(d)
                    ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800 dark:text-white'
                    : 'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
                }`}
              >
                {t(`automation.weekday.${['sun','mon','tue','wed','thu','fri','sat'][d]}`)}
              </button>
            ))}
          </div>
        )}
        {customKind === 'monthly' && (
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-sm text-gray-600 dark:text-gray-300">{t('automation.easy.monthly')}</label>
            <NumberDraftInput
              value={dayOfMonth}
              onChange={handleDayOfMonthChange}
              min={1}
              max={31}
              className={NUM_INPUT_CLS}
              ariaLabel={t('automation.easy.monthly')}
            />
          </div>
        )}
      </div>
    </div>
  )
}

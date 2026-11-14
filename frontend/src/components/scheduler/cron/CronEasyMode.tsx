'use client'

/**
 * EN: Cron easy mode editor configuring recurring schedules via daily, weekly, or monthly presets.
 * JA: 毎日、毎週、毎月などのプリセットを軸に定期スケジュールを構築する Cron 簡単指定エディター。
 */

import { useEffect, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { CronPresetDef } from '@/lib/scheduler'
import NumberDraftInput from '../NumberDraftInput'

interface Props {
  presets: CronPresetDef[]
  cron: string
  onChange: (cron: string, presetId?: string) => void
  selectedPresetId?: string
}

export default function CronEasyMode({ presets, cron, onChange, selectedPresetId }: Props) {
  const { t } = useI18n()
  const [hour, setHour] = useState<number>(3)
  const [minute, setMinute] = useState<number>(0)
  const [weekdays, setWeekdays] = useState<number[]>([])
  const [dayOfMonth, setDayOfMonth] = useState<number>(1)
  const [bucket, setBucket] = useState<string>(selectedPresetId || 'daily_3am')

  useEffect(() => {
    if (selectedPresetId) setBucket(selectedPresetId)
  }, [selectedPresetId])

  const apply = (presetId: string) => {
    setBucket(presetId)
    const preset = presets.find((p) => p.id === presetId)
    if (preset) onChange(preset.cron, presetId)
  }

  // EN: Guard against empty numeric draft inputs with `Number.isFinite` before generating cron strings.
  // JA: ドラフト入力が空欄の状態で適用された場合は `Number.isFinite` で安全にスキップする。
  const applyDaily = (h: number, m: number) => {
    if (!Number.isFinite(h) || !Number.isFinite(m)) return
    onChange(`${m} ${h} * * *`, 'custom_daily')
  }

  const applyWeekly = (h: number, m: number, days: number[]) => {
    if (!Number.isFinite(h) || !Number.isFinite(m)) return
    if (!days.length) return
    onChange(`${m} ${h} * * ${days.join(',')}`, 'custom_weekly')
  }

  const applyMonthly = (h: number, m: number, d: number) => {
    if (!Number.isFinite(h) || !Number.isFinite(m) || !Number.isFinite(d)) return
    onChange(`${m} ${h} ${d} * *`, 'custom_monthly')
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
            className={`rounded-2xl border px-3 py-2 text-xs font-bold transition ${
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
        <div className="text-xs font-bold text-gray-500 dark:text-gray-300">
          {t('scheduler.easy.custom_title')}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.hour')}</label>
          {/* EN: Draft-tolerant numeric input for hour field. JA: 一時空欄を許容する「時」数値入力欄。 */}
          <NumberDraftInput
            value={hour}
            onChange={(n) => setHour(n)}
            min={0}
            max={23}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.hour')}
          />
          <label className="text-xs text-gray-500">{t('scheduler.easy.minute')}</label>
          <NumberDraftInput
            value={minute}
            onChange={(n) => setMinute(n)}
            min={0}
            max={59}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.minute')}
          />
          <button type="button" onClick={() => applyDaily(hour, minute)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_daily')}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.weekly')}</label>
          {[1, 2, 3, 4, 5, 6, 0].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setWeekdays((cur) => (cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d]))}
              className={`rounded-xl border px-2 py-1 text-xs font-bold transition ${
                weekdays.includes(d)
                  ? 'border-pastel-pink bg-pastel-pink/30 text-gray-800'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-500 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
              }`}
            >
              {t(`scheduler.weekday.${['sun','mon','tue','wed','thu','fri','sat'][d]}`)}
            </button>
          ))}
          <button type="button" onClick={() => applyWeekly(hour, minute, weekdays)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_weekly')}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-gray-500">{t('scheduler.easy.monthly')}</label>
          <NumberDraftInput
            value={dayOfMonth}
            onChange={(n) => setDayOfMonth(n)}
            min={1}
            max={31}
            className={NUM_INPUT_CLS}
            ariaLabel={t('scheduler.easy.monthly')}
          />
          <button type="button" onClick={() => applyMonthly(hour, minute, dayOfMonth)} className="rounded-2xl bg-pastel-blue/20 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-blue/40 dark:bg-dream-surface dark:text-white">
            {t('scheduler.easy.apply_monthly')}
          </button>
        </div>
      </div>
    </div>
  )
}

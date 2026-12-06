'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cron GUI builder switching between easy presets, advanced fields, and direct expression editing.
 * JA: 簡単プリセット、詳細フィールド、および直接入力を切り替える Cron GUI ビルダー。
 */

import { useEffect, useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { schedulerApi } from '@/lib/api'
import { translateI18nText } from '@/lib/utils'
import {
  buildCronFromFields,
  parseCronToFields,
  validateCronSyntax,
  type CronFieldsState,
  type CronPresetDef,
} from '@/lib/scheduler'
import { describeSchedule } from '@/lib/scheduler/describe'
import CronEasyMode from './CronEasyMode'
import CronAdvancedMode from './CronAdvancedMode'
import CronDirectInput from './CronDirectInput'

interface Props {
  cron: string
  seconds: string
  year: string
  timezone: string
  fields?: CronFieldsState
  mode?: 'easy' | 'advanced' | 'raw'
  presetId?: string
  presets: CronPresetDef[]
  onChange: (next: {
    cron: string
    seconds: string
    year: string
    timezone: string
    fields: CronFieldsState
    mode: 'easy' | 'advanced' | 'raw'
    presetId?: string
  }) => void
}

const TAB_ACTIVE =
  'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
const TAB_IDLE =
  'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'

export default function CronBuilder({
  cron,
  seconds,
  year,
  timezone,
  fields,
  mode = 'easy',
  presetId,
  presets,
  onChange,
}: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'easy' | 'advanced' | 'raw'>(mode)
  const [, setLocalFields] = useState<CronFieldsState>(
    fields ?? parseCronToFields(cron, seconds, year),
  )
  const [preview, setPreview] = useState<{
    valid: boolean
    reason?: string | null
    description?: { fallback?: string }
  }>({ valid: true })

  const validation = useMemo(() => validateCronSyntax(cron), [cron])

  useEffect(() => {
    setLocalFields(fields ?? parseCronToFields(cron, seconds, year))
    setTab(mode)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cron, seconds, year, mode])

  // バックエンドへ問い合わせて自然文 (description.fallback) のみを取得する。
  // 次回実行予定は SchedulerPreviewPanel が一元的に表示する。
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const res = await schedulerApi.cronPreview({
          cron,
          seconds,
          year,
          timezone,
          // count=0 にしても API 側のデフォルトが 5 のため、UI 側で next_runs を捨てる方針
          count: 1,
        })
        if (!cancelled) {
          setPreview({
            valid: res.data.valid,
            reason: res.data.reason,
            description: res.data.description,
          })
        }
      } catch {
        if (!cancelled) setPreview({ valid: false, reason: 'request_failed' })
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [cron, seconds, year, timezone])

  const updateFromFields = (next: CronFieldsState) => {
    setLocalFields(next)
    const built = buildCronFromFields(next)
    onChange({
      cron: built.cron,
      seconds: built.seconds,
      year: built.year,
      timezone,
      fields: next,
      mode: tab,
      presetId,
    })
  }

  const updateFromEasy = (nextCron: string, preset?: string) => {
    const f = parseCronToFields(nextCron, seconds, year)
    setLocalFields(f)
    onChange({ cron: nextCron, seconds, year, timezone, fields: f, mode: 'easy', presetId: preset })
  }

  const updateFromRaw = (next: { cron: string; seconds: string; year: string; timezone: string }) => {
    const f = parseCronToFields(next.cron, next.seconds, next.year)
    setLocalFields(f)
    onChange({ ...next, fields: f, mode: 'raw', presetId })
  }

  // localFields は state として保持しているがレンダーには使わない。
  // (CronAdvancedMode へは props.fields を直接流す)
  const advFields = fields ?? parseCronToFields(cron, seconds, year)

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setTab('easy')}
          className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${tab === 'easy' ? TAB_ACTIVE : TAB_IDLE}`}
        >
          {t('scheduler.cron_tab.easy')}
        </button>
        <button
          type="button"
          onClick={() => setTab('advanced')}
          className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${tab === 'advanced' ? TAB_ACTIVE : TAB_IDLE}`}
        >
          {t('scheduler.cron_tab.advanced')}
        </button>
        <button
          type="button"
          onClick={() => setTab('raw')}
          className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${tab === 'raw' ? TAB_ACTIVE : TAB_IDLE}`}
        >
          {t('scheduler.cron_tab.raw')}
        </button>
      </div>

      {tab === 'easy' && (
        <CronEasyMode presets={presets} cron={cron} onChange={updateFromEasy} selectedPresetId={presetId} />
      )}
      {tab === 'advanced' && <CronAdvancedMode fields={advFields} onChange={updateFromFields} />}
      {tab === 'raw' && (
        <CronDirectInput
          cron={cron}
          seconds={seconds}
          year={year}
          timezone={timezone}
          onChange={updateFromRaw}
        />
      )}

      {/* EN: Aggregate cron expression and localized summary into a single card while keeping upcoming runs in SchedulerPreviewPanel.
          JA: Cron 式とローカライズ済み自然文サマリーを 1 枚のカードに集約（次回実行予定は SchedulerPreviewPanel で表示）。 */}
      <div className="rounded-2xl bg-pastel-blue/10 p-3 dark:bg-dream-bg/60">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold text-gray-500">{t('scheduler.cron_summary')}</span>
          <code className="rounded-xl bg-white/70 px-2 py-1 text-xs font-mono text-gray-700 dark:bg-dream-surface dark:text-gray-200">
            {cron}
          </code>
          {!validation.ok && (
            <span className="text-xs text-red-500">
              {t('scheduler.cron_invalid', { reason: translateI18nText(validation.reason, t, '') })}
            </span>
          )}
          {preview && preview.valid === false && validation.ok && (
            <span className="text-xs text-amber-500">
              {t('scheduler.cron_warning', { reason: translateI18nText(preview.reason, t, '') })}
            </span>
          )}
        </div>
        <p className="mt-2 text-sm text-gray-700 dark:text-gray-200">
          {describeSchedule(t, {
            kind: 'cron',
            cron,
            seconds,
            year,
            timezone,
            interval_seconds: 0,
            run_at: '',
            start_at: '',
            end_at: '',
            time_window_start: '',
            time_window_end: '',
            jitter_seconds: 0,
            delay_seconds: 0,
          })}
        </p>
        <p className="mt-1 text-xs text-gray-400">{t('scheduler.cron_next_runs_hint')}</p>
      </div>
    </div>
  )
}

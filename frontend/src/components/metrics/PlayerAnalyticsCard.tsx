'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How many people played, when it was busiest, and how long they stayed.
 * JA: 何人が遊んだか、いちばん混んだのはいつか、どれくらい遊んだかを示す。
 */
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { utcHourToLocal } from '@/lib/datetimeTz'
import { formatDuration } from '@/lib/metricsFormat'
import { translateKeySafe } from '@/lib/utils'
import type { PlayerAnalysis } from '@/types'

interface Props {
  data: PlayerAnalysis | null
  timezone: string
  formatIso: (iso: string | null) => string
}

export default function PlayerAnalyticsCard({ data, timezone, formatIso }: Props) {
  const { t } = useI18n()
  if (!data) return null
  const missing = t('analytics.not_measured')
  const people = (count: number | null) => (count == null ? missing : t('analytics.people', { count }))
  const facts: [string, string][] = [
    [t('analytics.pa_peak'), people(data.peak_concurrent)],
    [t('analytics.pa_peak_at'), data.peak_at ? formatIso(data.peak_at) : missing],
    [t('analytics.pa_peak_hour'), data.peak_hour == null ? missing : utcHourToLocal(data.peak_hour, timezone)],
    [t('analytics.pa_avg'), people(data.avg_concurrent)],
    [t('analytics.pa_sessions'), String(data.session_count)],
    [t('analytics.pa_avg_session'), data.avg_session_seconds == null ? missing : formatDuration(data.avg_session_seconds, t)],
  ]
  return (
    <SectionCard title={t('analytics.player_analysis_title')}>
      {data.unavailable_reason ? (
        <p className="py-4 text-center text-sm text-gray-600 dark:text-gray-300">
          {t('analytics.player_analysis_unavailable', { reason: translateKeySafe(t, `analytics.pa_reason_${data.unavailable_reason}`, data.unavailable_reason) })}
        </p>
      ) : (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-3 xl:grid-cols-6">
          {facts.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-gray-600 dark:text-gray-300">{label}</dt>
              <dd className="text-lg font-extrabold text-gray-800 dark:text-white">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="text-xs text-gray-600 dark:text-gray-300">{t('analytics.player_analysis_note')}</p>
    </SectionCard>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Analytical card summarizing player concurrency, peak hours, and session statistics.
 * JA: 同時接続数、ピーク時間帯、およびセッション滞在統計を要約表示するプレイヤー分析カード。
 */

import type { PlayerAnalysis } from '@/types'
import { formatDuration } from '@/lib/metricsFormat'
import { translateKeySafe } from '@/lib/utils'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

/**
 * EN: Player analytics card summarizing concurrent counts, peak hours, and session length.
 * JA: 同時接続数、ピーク時間帯、および平均セッション時間を要約表示するプレイヤー分析カード。
 */

interface Props {
  data: PlayerAnalysis | null
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
  fmtHour: (hour: number | null) => string
}

export default function PlayerAnalyticsCard({ data, t, fmtTime, fmtHour }: Props) {
  if (!data) return null
  const nm = t('analytics.not_measured')
  const item = (label: string, value: string) => (
    <div className="min-w-0">
      <div className="text-[11px] font-semibold text-gray-400">{label}</div>
      <div className="truncate text-lg font-black text-gray-800 dark:text-white" title={value}>{value}</div>
    </div>
  )
  return (
    <div className="card-puffy p-4 min-w-0" role="region" aria-label={t('analytics.players')}>
      <h3 className="mb-3 font-black text-gray-800 dark:text-white flex items-center gap-2">
        <YumekawaIcon name="users" tone="purple" size={16} />
        <span>{t('analytics.player_analysis_title')}</span>
      </h3>
      {data.unavailable_reason ? (
        <div className="py-6 text-center text-sm text-amber-500 font-semibold">
          {t('analytics.player_analysis_unavailable', {
            reason: translateKeySafe(t, `analytics.pa_reason_${data.unavailable_reason}`, data.unavailable_reason),
          })}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
          {item(t('analytics.pa_avg'), data.avg_concurrent == null ? nm : String(data.avg_concurrent))}
          {item(t('analytics.pa_peak'), data.peak_concurrent == null ? nm : String(data.peak_concurrent))}
          {item(t('analytics.pa_peak_at'), data.peak_at ? fmtTime(data.peak_at) : nm)}
          {item(t('analytics.pa_peak_hour'), fmtHour(data.peak_hour))}
          {item(t('analytics.pa_sessions'), String(data.session_count))}
          {item(t('analytics.pa_avg_session'), data.avg_session_seconds == null ? nm : formatDuration(data.avg_session_seconds, t))}
        </div>
      )}
      <p className="mt-3 text-[11px] text-gray-400 font-semibold">{t('analytics.player_analysis_note')}</p>
    </div>
  )
}

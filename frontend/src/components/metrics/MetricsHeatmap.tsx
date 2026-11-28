'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Day-of-week by hour activity heatmap visualizing player traffic density and resource load patterns.
 * JA: 曜日×時間帯別のプレイヤー滞在密度および負荷傾向を可視化するアクティビティヒートマップ。
 */

import { useMemo } from 'react'
import type { Heatmap, HeatmapField } from '@/types'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { DESIGN_HEX } from '@/lib/designTokens'
import { MetricFieldIcon } from '@/components/icons/semanticIcons'

/**
 * EN: Day-of-week by hour activity heatmap normalizing metric averages.
 * JA: 指標平均値を正規化表示する曜日×時間帯アクティビティヒートマップ。
 */

interface Props {
  data: Heatmap | null
  field: HeatmapField
  timezone: string
  t: (key: string, params?: Record<string, string | number>) => string
  /**
   * EN: Warning flag indicating server-side query sampling limit was reached.
   * JA: サーバー側クエリ取得件数上限に達したことを示す警告フラグ。
   */
  truncated?: boolean
}

const WD_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

function cellColor(avg: number | null, max: number | null): string {
  if (avg == null || max == null || max <= 0) return DESIGN_HEX.chartGrid
  const ratio = Math.max(0, Math.min(1, avg / max))
  // EN: Monochromatic blue scale from light pastel blue to deep navy for colorblind accessibility.
  // JA: 薄い青から濃い青の単色スケール（色覚多様性に配慮し色相は固定）。
  const base = [189, 224, 254] // pastelBlue
  const dark = [30, 90, 200]
  const c = base.map((b, i) => Math.round(b + (dark[i] - b) * ratio))
  return `rgb(${c[0]},${c[1]},${c[2]})` // design-allow: ヒートマップの動的濃淡 (recharts 外の動的色)
}

export default function MetricsHeatmap({ data, field, timezone, t, truncated = false }: Props) {
  const unit = (data?.unit || 'count') as MetricUnit
  const grid = useMemo(() => {
    const g: (number | null)[][] = Array.from({ length: 7 }, () => Array(24).fill(null))
    if (data) for (const c of data.cells) g[c.weekday][c.hour] = c.avg
    return g
  }, [data])

  if (!data) return null
  const hours = Array.from({ length: 24 }, (_, i) => i)

  return (
    <div className="card-puffy p-4 min-w-0" role="region" aria-label={t('analytics.heatmap_title')}>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-black text-gray-800 dark:text-white flex items-center gap-2">
          <MetricFieldIcon i18nKey="analytics.heatmap_title" size={16} />
          <span>{t('analytics.heatmap_title')} — {t(`analytics.hm_field_${field}`)}</span>
        </h3>
        <span className="text-[11px] font-semibold text-gray-400">
          {t('analytics.heatmap_tz', { tz: timezone, basis: data.timezone_basis })}
        </span>
      </div>
      <div className="overflow-x-auto">
        <div className="w-full min-w-[560px]">
          <div className="flex">
            <div className="w-10 shrink-0" />
            {hours.map(h => (
              <div key={h} className="flex-1 text-center text-[9px] font-semibold text-gray-400">
                {h % 3 === 0 ? h : ''}
              </div>
            ))}
          </div>
          {grid.map((row, wd) => (
            <div key={wd} className="flex items-center gap-0.5 py-0.5">
              <div className="w-10 shrink-0 text-[10px] font-bold text-gray-500 dark:text-gray-300">
                {t(`analytics.wd_${WD_KEYS[wd]}`)}
              </div>
              {row.map((avg, h) => (
                <div
                  key={h}
                  tabIndex={0}
                  role="img"
                  aria-label={`${t(`analytics.wd_${WD_KEYS[wd]}`)} ${h}:00 — ${avg == null ? t('analytics.not_measured') : formatByUnit(avg, unit)}`}
                  title={avg == null ? t('analytics.not_measured') : formatByUnit(avg, unit)}
                  className="h-5 flex-1 rounded-sm outline-none focus:ring-2 focus:ring-pastel-blue sm:h-6 lg:h-7"
                  style={{ backgroundColor: cellColor(avg, data.max_value) }}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px] font-semibold text-gray-400">
        <span>{t('analytics.heatmap_low')}</span>
        <div className="h-2 w-24 rounded" style={{ background: `linear-gradient(to right, ${DESIGN_HEX.pastelBlue}, rgb(30,90,200))` }} />
        <span>{t('analytics.heatmap_high')}</span>
        <span className="ml-auto" title={t('analytics.dq_measured_help')}>
          {t('analytics.dq_measured', { measured: data.measured_count, missing: data.missing_count })}
        </span>
      </div>
      {/* EN: Heatmap data quality note and sample count breakdown. JA: ヒートマップデータ品質注記およびサンプル内訳。 */}
      <div className="mt-1 text-[10px] font-semibold text-gray-400">
        {t('analytics.heatmap_dq_note')}
      </div>
      {truncated && (
        <div className="mt-1 text-[11px] font-semibold text-amber-500">{t('analytics.dq_truncated')}</div>
      )}
    </div>
  )
}

'use client'
import { useMemo } from 'react'
import type { Heatmap, HeatmapField } from '@/types'
import { formatByUnit, type MetricUnit } from '@/lib/metricsFormat'
import { DESIGN_HEX } from '@/lib/designTokens'

/**
 * [第3回追加: 改修2] 曜日×時間帯ヒートマップ。
 *
 * - 指標 (プレイヤー数 / CPU負荷 / TPS / MSPT / tick lag) を選択可能。
 * - バックエンド集計は UTC バケット。ローカル TZ への再分類は行わず、
 *   表示タイムゾーンを明示する (DST ポリシーは改修レポート §2 改修2)。
 * - セル色は avg を max_value で正規化。色だけに依存しないよう、
 *   ホバー/フォーカスで数値ツールチップと aria-label を提供する。
 * - 観測の無いセルは null (グレー) として「欠測」を視覚的に示す。
 */

interface Props {
  data: Heatmap | null
  field: HeatmapField
  timezone: string
  t: (key: string, params?: Record<string, string | number>) => string
}

const WD_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

function cellColor(avg: number | null, max: number | null): string {
  if (avg == null || max == null || max <= 0) return DESIGN_HEX.chartGrid
  const ratio = Math.max(0, Math.min(1, avg / max))
  // 薄い青 → 濃い青 の単色スケール (色覚多様性に配慮し色相は変えない)。
  const base = [189, 224, 254] // pastelBlue
  const dark = [30, 90, 200]
  const c = base.map((b, i) => Math.round(b + (dark[i] - b) * ratio))
  return `rgb(${c[0]},${c[1]},${c[2]})` // design-allow: ヒートマップの動的濃淡 (recharts 外の動的色)
}

export default function MetricsHeatmap({ data, field, timezone, t }: Props) {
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
        <h3 className="font-black text-gray-800 dark:text-white">
          {t('analytics.heatmap_title')} — {t(`analytics.hm_field_${field}`)}
        </h3>
        <span className="text-[11px] font-semibold text-gray-400">
          {t('analytics.heatmap_tz', { tz: timezone, basis: data.timezone_basis })}
        </span>
      </div>
      <div className="overflow-x-auto">
        <div className="inline-block min-w-[560px]">
          <div className="flex">
            <div className="w-10 shrink-0" />
            {hours.map(h => (
              <div key={h} className="flex-1 text-center text-[9px] font-semibold text-gray-400">
                {h % 3 === 0 ? h : ''}
              </div>
            ))}
          </div>
          {grid.map((row, wd) => (
            <div key={wd} className="flex items-center gap-px py-px">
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
                  className="h-4 flex-1 rounded-sm outline-none focus:ring-2 focus:ring-pastel-blue"
                  style={{ backgroundColor: cellColor(avg, data.max_value) }}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-2 flex items-center gap-2 text-[10px] font-semibold text-gray-400">
        <span>{t('analytics.heatmap_low')}</span>
        <div className="h-2 w-24 rounded" style={{ background: `linear-gradient(to right, ${DESIGN_HEX.pastelBlue}, rgb(30,90,200))` }} />
        <span>{t('analytics.heatmap_high')}</span>
        <span className="ml-auto">
          {t('analytics.dq_measured', { measured: data.measured_count, missing: data.missing_count })}
        </span>
      </div>
    </div>
  )
}

'use client'

/**
 * EN: Historical baseline comparison panel calculating metric deltas against previous days, weeks, or months.
 * JA: 前日、前週、前月との指標差分および増減率を算出・比較するベースライン比較パネル。
 */

import { useEffect, useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import type { BaselineCompare } from '@/types'

const BASELINES = ['prev_day', 'prev_week', 'prev_month'] as const
const METRICS = ['cpu_percent', 'memory_mb', 'player_count', 'tps', 'mspt'] as const

export default function BaselinePanel({
  serverId,
  rangeParams,
}: {
  serverId: string
  rangeParams: Record<string, string | number>
}) {
  const { t } = useI18n()
  const [baseline, setBaseline] = useState<(typeof BASELINES)[number]>('prev_day')
  const [metric, setMetric] = useState<(typeof METRICS)[number]>('cpu_percent')
  const [data, setData] = useState<BaselineCompare | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    setFailed(false)
    metricsApi.baseline(serverId, { ...rangeParams, baseline, metric })
      .then(r => { if (!cancelled) setData(r.data) })
      .catch(() => { if (!cancelled) { setData(null); setFailed(true) } })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId, baseline, metric, JSON.stringify(rangeParams)])

  const fmt = (v: number | null | undefined) => (v == null ? t('analytics.baseline_na') : String(v))

  return (
    <div className="card-puffy p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.baseline_title')}</h3>
      <div className="flex flex-wrap gap-2 text-xs">
        <select value={baseline} onChange={e => setBaseline(e.target.value as any)}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold">
          {BASELINES.map(b => <option key={b} value={b}>{t(`analytics.baseline_${b}`)}</option>)}
        </select>
        <select value={metric} onChange={e => setMetric(e.target.value as any)}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold">
          {METRICS.map(m => <option key={m} value={m}>{t(`analytics.hm_field_${m}`)}</option>)}
        </select>
      </div>
      {failed && <p className="text-xs text-red-500 font-semibold">{t('analytics.error_generic')}</p>}
      {data && data.status === 'insufficient_data' && (
        <p className="text-xs text-amber-500 font-semibold">{t('analytics.baseline_insufficient')}</p>
      )}
      {data && data.status === 'ok' && (
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-gray-400">
              <th className="py-1">{t('analytics.baseline_current')}</th>
              <th className="py-1">{t('analytics.baseline_window')}</th>
              <th className="py-1">{t('analytics.baseline_diff')}</th>
              <th className="py-1">{t('analytics.baseline_pct')}</th>
            </tr>
          </thead>
          <tbody className="font-semibold text-gray-700 dark:text-gray-200">
            <tr>
              <td className="py-1">{fmt(data.current.avg)} ({data.current.measured_count})</td>
              <td className="py-1">{fmt(data.baseline_window.avg)} ({data.baseline_window.measured_count})</td>
              <td className="py-1">{fmt(data.diff)}</td>
              <td className="py-1">{data.pct_change == null ? t('analytics.baseline_na') : `${data.pct_change}%`}</td>
            </tr>
          </tbody>
        </table>
      )}
    </div>
  )
}

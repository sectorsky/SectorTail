'use client'

/**
 * EN: Predictive capacity forecast card estimating disk, memory, and player trends via linear regression.
 * JA: 線形回帰分析を用いてディスク空き容量、メモリ、プレイヤー数の推移を予測する容量予測カード。
 */

import { useEffect, useState } from 'react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import type { Forecast } from '@/types'

const METRICS = ['disk_free_mb', 'world_size_mb', 'memory_mb', 'player_count'] as const

export default function ForecastCard({ serverId }: { serverId: string }) {
  const { t } = useI18n()
  const [metric, setMetric] = useState<(typeof METRICS)[number]>('disk_free_mb')
  const [days, setDays] = useState(30)
  const [data, setData] = useState<Forecast | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    setFailed(false)
    metricsApi.forecast(serverId, { metric, days, history_days: 30 })
      .then(r => { if (!cancelled) setData(r.data) })
      .catch(() => { if (!cancelled) { setData(null); setFailed(true) } })
    return () => { cancelled = true }
  }, [serverId, metric, days])

  // EN: Localized status text resolution with fallback.
  // JA: フォールバック付きのローカライズステータス文言解決。
  // 翻訳結果がキーと一致 (= 未定義) なら forecast_status_unknown へフォールバックする。
  const statusText = data && data.status !== 'ok'
    ? (() => {
        const key = `analytics.forecast_status_${data.status}`
        const translated = t(key)
        return translated !== key ? translated : t('analytics.forecast_status_unknown')
      })()
    : ''

  return (
    <div className="card-puffy p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.forecast_title')}</h3>
      <div className="flex flex-wrap gap-2 text-xs">
        <select value={metric} onChange={e => setMetric(e.target.value as any)}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold">
          {METRICS.map(m => <option key={m} value={m}>{t(`analytics.hm_field_${m}`)}</option>)}
        </select>
        <select value={days} onChange={e => setDays(Number(e.target.value))}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold">
          {[7, 30, 90].map(d => <option key={d} value={d}>{d}d</option>)}
        </select>
      </div>
      {failed && <p className="text-xs text-red-500 font-semibold">{t('analytics.error_generic')}</p>}
      {data && data.status !== 'ok' && (
        <p className="text-xs text-amber-500 font-semibold">{statusText}</p>
      )}
      {data?.status === 'ok' && data.prediction && (
        <div className="text-xs space-y-1 font-semibold text-gray-700 dark:text-gray-200">
          {/* EN: Prediction value and confidence interval display. JA: 予測値および信頼区間の表示。 */}
          <p>{t('analytics.forecast_prediction', { days })}: {data.prediction.value}
            {' '}({t('analytics.forecast_ci_range', { lower: data.prediction.lower, upper: data.prediction.upper })})</p>
          <p className="text-gray-400">
            {t('analytics.forecast_method')}: {data.method} /{' '}
            {t('analytics.forecast_window')}: {data.window_days}d /{' '}
            {t('analytics.forecast_points')}: {data.points} / R²={data.r2}
          </p>
        </div>
      )}
    </div>
  )
}

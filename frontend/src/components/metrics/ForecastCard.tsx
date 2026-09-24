'use client'
/**
 * [第5回追加: 監査 Phase4 / 改修8] 容量予測カード。
 *
 * ディスク空き容量 / メモリ / プレイヤー数の傾向を線形回帰で予測する。
 * データ不足・傾向不安定・季節性が強い場合は「予測不能」を明示し、
 * 予測値には計算期間・方法・95% 信頼区間を併記する。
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

  // [TSK-07] バックエンドが将来新しい status を返してもキーが生表示されないよう、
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
          {/* [TSK-05] 信頼区間の文字列連結を廃止し、プレースホルダー付きキー
              analytics.forecast_ci_range ({lower}/{upper}) へ置換 */}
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

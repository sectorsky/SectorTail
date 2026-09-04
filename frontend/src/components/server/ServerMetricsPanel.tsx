'use client'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import type { Metric } from '@/types'

interface Props {
  metrics: (Metric & { time?: string })[]
  t: (key: string, params?: Record<string, string | number>) => string
  /** 改修10: 読み込み中 / エラー / 権限不足を区別表示する */
  loading?: boolean
  errorKey?: string | null
}

/**
 * サーバー詳細画面の直近1時間メトリクスパネル。
 *
 * [今回改修: 監査 Phase1 / ダッシュボード改修8, 10]
 *  - 改修8: 単位別に軸を分離 (CPU% は左軸 0〜100、TPS は 0〜20 の専用軸、
 *    メモリ MB / プレイヤー数は右軸)。期間は「直近1時間」と明記済み。
 *  - 改修10: 読み込み中・権限不足・取得エラー・データなしを区別表示する
 *    (空 catch で握りつぶさない)。
 *  - TPS は実測がある場合のみ系列表示し、非対応時は注記を表示。
 */
export default function ServerMetricsPanel({ metrics, t, loading = false, errorKey = null }: Props) {
  const hasTps = metrics.some(m => m.tps != null)
  const latest = metrics.length > 0 ? metrics[metrics.length - 1] : null
  const tpsStatus = latest?.tps_status ?? 'not_measured'
  const notMeasured = t('analytics.not_measured')
  return (
    <div className="card-puffy p-6">
      <h3 className="mb-2 font-black text-gray-800 dark:text-white">{t('server_detail.metrics_title')}</h3>
      <p className="mb-3 text-xs text-gray-400 font-semibold">{t('server_detail.metrics_period_note')}</p>
      {loading ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('server_detail.metrics_loading')}</div>
      ) : errorKey === 'forbidden' ? (
        <div className="py-10 text-center text-sm text-red-500 font-semibold">{t('server_detail.metrics_forbidden')}</div>
      ) : errorKey === 'error' ? (
        <div className="py-10 text-center text-sm text-red-500 font-semibold">{t('server_detail.metrics_error')}</div>
      ) : metrics.length === 0 ? (
        <div className="py-10 text-center text-sm text-gray-400">{t('server_detail.metrics_empty')}</div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={metrics}>
              <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} />
              {/* 単位別の軸分離: 左=CPU%、右=MB/人数、tps=専用 (0〜20) */}
              <YAxis yAxisId="pct" domain={[0, 100]} tick={{ fontSize: 11 }} />
              <YAxis yAxisId="raw" orientation="right" tick={{ fontSize: 11 }} />
              {hasTps && <YAxis yAxisId="tps" orientation="right" domain={[0, 20]} hide />}
              <Tooltip
                contentStyle={{ borderRadius: '12px', border: `1px solid ${DESIGN_HEX.pastelBlue}` }}
                formatter={(v, name) => {
                  if (v == null) return [notMeasured, name]
                  const n = Number(v)
                  const key = String(name)
                  if (key === t('server_detail.metrics_cpu')) return [formatPercent(n), name]
                  if (key === t('server_detail.metrics_memory')) return [formatMb(n), name]
                  if (key === t('server_detail.metrics_tps')) return [formatTps(n), name]
                  return [String(n), name]
                }}
              />
              <Legend />
              <Line yAxisId="pct" type="monotone" dataKey="cpu_percent" name={t('server_detail.metrics_cpu')} stroke={DESIGN_HEX.pastelBlue} strokeWidth={2} dot={false} connectNulls={false} />
              <Line yAxisId="raw" type="monotone" dataKey="memory_mb" name={t('server_detail.metrics_memory')} stroke={DESIGN_HEX.pastelPink} strokeWidth={2} dot={false} connectNulls={false} />
              <Line yAxisId="raw" type="monotone" dataKey="player_count" name={t('server_detail.metrics_players')} stroke={DESIGN_HEX.pastelPurple} strokeWidth={2} dot={false} connectNulls={false} />
              {hasTps && (
                <Line yAxisId="tps" type="monotone" dataKey="tps" name={t('server_detail.metrics_tps')} stroke={DESIGN_HEX.pastelGreen} strokeWidth={2} dot={false} connectNulls={false} />
              )}
            </LineChart>
          </ResponsiveContainer>
          {!hasTps && tpsStatus === 'not_supported' && (
            <p className="mt-2 text-xs text-amber-500 font-semibold">{t('server_detail.metrics_not_supported')}</p>
          )}
        </>
      )}
    </div>
  )
}

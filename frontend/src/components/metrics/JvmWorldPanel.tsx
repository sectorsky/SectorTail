'use client'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { DESIGN_HEX } from '@/lib/designTokens'
import { formatCount, formatMb, formatMs } from '@/lib/metricsFormat'
import type { Metric, MetricsCapabilities } from '@/types'

type Cap = { supported: boolean; reason?: string | null; note?: string | null }

interface Props {
  data: (Metric & { time?: string })[]
  caps: MetricsCapabilities | null
  t: (key: string, params?: Record<string, string | number>) => string
  /** サーバー詳細パネル等での埋め込み時に高さを抑える */
  height?: number
}

/**
 * [第7回追加: 監査 F-14/F-16] JVM Heap・GC / Tile Entity・チャンク表示パネル。
 *
 * - 単位別にグラフを分離する (MB 軸 / ms 軸 / 個数軸を混在させない)。
 * - 連携未設定・非対応の場合は値を捏造せず、「未計測 + 理由」を表示する
 *   (理由は capabilities API の reason/note コードを i18n 翻訳)。
 * - gc_time_ms は JVM 起動からの累積ミリ秒 (単調増加) であることを注記する。
 */
export default function JvmWorldPanel({ data, caps, t, height = 200 }: Props) {
  const capOf = (key: string): Cap | undefined => caps?.metrics?.[key] as Cap | undefined
  const reasonText = (c?: Cap): string => {
    if (!c) return t('analytics.not_measured')
    if (c.supported) return ''
    const base = c.reason ? t(`analytics.cap_reason_${c.reason}`) : t('analytics.not_supported')
    const note = c.note ? ` (${t(`analytics.cap_note_${c.note}`)})` : ''
    return `${base}${note}`
  }
  const notMeasured = t('analytics.not_measured')
  const latest = data.length > 0 ? data[data.length - 1] : null

  const jvmCap = capOf('jvm_heap')
  const worldCap = capOf('tile_entity_count')
  const hasJvm = data.some(d => d.jvm_heap_used_mb != null || d.jvm_heap_max_mb != null)
  const hasGc = data.some(d => d.gc_time_ms != null)
  const hasWorld = data.some(d => d.tile_entity_count != null || d.loaded_chunks_count != null)

  const noteBox = (text: string) => (
    <div className="py-8 text-center text-sm text-amber-500 font-semibold">
      {t('analytics.integration_unavailable', { reason: text })}
    </div>
  )

  return (
    <div className="space-y-4">
      <h2 className="font-black text-gray-800 dark:text-white">{t('analytics.section_jvm_world')}</h2>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* ── F-14: JVM Heap 使用量 (MB 軸) ── */}
        <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.jvm_heap_title')}`}>
          <h3 className="mb-3 font-black text-gray-800 dark:text-white break-words">{t('analytics.jvm_heap_title')}</h3>
          {jvmCap && !jvmCap.supported ? noteBox(reasonText(jvmCap)) : !hasJvm ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit="MB" />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatMb(Number(v)), '']}
                />
                <Legend />
                <Line type="monotone" dataKey="jvm_heap_used_mb" name={t('analytics.jvm_heap_used')} stroke={DESIGN_HEX.pastelPurple} strokeWidth={2} dot={false} connectNulls={false} />
                <Line type="monotone" dataKey="jvm_heap_max_mb" name={t('analytics.jvm_heap_max')} stroke={DESIGN_HEX.neonPurple} strokeWidth={2} strokeDasharray="6 4" dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* ── F-14: GC 時間 (ms 軸・累積値) ── */}
        <div className="card-puffy p-6 min-w-0" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.jvm_gc_title')}`}>
          <h3 className="mb-3 font-black text-gray-800 dark:text-white break-words">{t('analytics.jvm_gc_title')}</h3>
          {jvmCap && !jvmCap.supported ? noteBox(reasonText(jvmCap)) : !hasGc ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} unit="ms" />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatMs(Number(v)), t('analytics.gc_time')]}
                />
                <Line type="monotone" dataKey="gc_time_ms" name={t('analytics.gc_time')} stroke={DESIGN_HEX.neonYellow} strokeWidth={2} dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* ── F-16: Tile Entity 数 / ロード済みチャンク数 (個数軸) ── */}
        <div className="card-puffy p-6 min-w-0 lg:col-span-2" role="figure" aria-label={`${t('analytics.chart_aria_prefix')}${t('analytics.world_advanced_title')}`}>
          <div className="mb-3 flex items-center justify-between gap-2 flex-wrap">
            <h3 className="font-black text-gray-800 dark:text-white break-words">{t('analytics.world_advanced_title')}</h3>
            {latest?.world_load_time_ms != null && (
              <span className="text-xs font-semibold text-gray-400">
                {t('analytics.world_load_time_latest', { value: formatMs(latest.world_load_time_ms) })}
              </span>
            )}
          </div>
          {worldCap && !worldCap.supported ? noteBox(reasonText(worldCap)) : !hasWorld ? (
            <div className="py-8 text-center text-sm text-gray-400">{notMeasured}</div>
          ) : (
            <ResponsiveContainer width="100%" height={height}>
              <LineChart data={data}>
                <CartesianGrid strokeDasharray="3 3" stroke={DESIGN_HEX.chartGrid} />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ borderRadius: '12px' }}
                  formatter={(v) => [v == null ? notMeasured : formatCount(Number(v)), '']}
                />
                <Legend />
                <Line type="monotone" dataKey="tile_entity_count" name={t('analytics.tile_entities')} stroke={DESIGN_HEX.pastelGreen} strokeWidth={2} dot={false} connectNulls={false} />
                <Line type="monotone" dataKey="loaded_chunks_count" name={t('analytics.loaded_chunks')} stroke={DESIGN_HEX.neonBlue} strokeWidth={2} dot={false} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
    </div>
  )
}

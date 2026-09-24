'use client'
import { useMemo } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, X } from 'lucide-react'
import type { Metric } from '@/types'

/**
 * [TSK-05 新規] 欠測データ内訳モーダル。
 *
 * 画面トップの欠測バッジ (analytics.error_partial_detail) をタッチ可能なボタン化し、
 * クリックで本モーダルを開いて「何が欠損し、何が収集できているか」を一覧表示する。
 * データは既にページ側が保持する metrics 配列からフロント側で集計するため、
 * 追加の API 呼び出しは行わない。
 *
 * モーダル作法は既存実装 (旧 PrivacyConsentModal) に倣う:
 *  framer-motion の AnimatePresence / motion、z-[10000]、背景クリックで閉じる、
 *  role="dialog" / aria-modal="true"、max-h-[90vh] overflow-y-auto でモバイル対応。
 */

interface Props {
  open: boolean
  onClose: () => void
  metrics: Metric[]
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
}

// 指標別 実測/欠測の対象フィールド。
// labelKey は既存の i18n キー (ja/en 対称) を再利用する。
const FIELD_DEFS: { field: keyof Metric; labelKey: string }[] = [
  { field: 'cpu_percent', labelKey: 'analytics.cpu' },
  { field: 'memory_mb', labelKey: 'analytics.memory' },
  { field: 'player_count', labelKey: 'analytics.players' },
  { field: 'tps', labelKey: 'analytics.tps_short' },
  { field: 'mspt', labelKey: 'analytics.mspt_short' },
  { field: 'tick_lag_ms', labelKey: 'analytics.hm_field_tick_lag_ms' },
  { field: 'host_cpu_percent', labelKey: 'analytics.host_cpu' },
  { field: 'host_memory_percent', labelKey: 'analytics.host_memory' },
  { field: 'disk_used_percent', labelKey: 'analytics.disk_used' },
  { field: 'jvm_heap_used_mb', labelKey: 'analytics.jvm_heap_used' },
]

// 収集ステータスの表示順と既存ラベルキー (quality_* は既存 i18n キー)。
const STATUS_ORDER = ['ok', 'partial', 'failed', 'not_running', 'unreachable'] as const

export default function MissingDataDetailModal({ open, onClose, metrics, t, fmtTime }: Props) {
  // ── 収集ステータス別件数 (出現したもののみ) ──
  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const m of metrics) {
      const st = m.collection_status || 'other'
      counts[st] = (counts[st] ?? 0) + 1
    }
    return counts
  }, [metrics])

  // ── 指標別 実測 / 欠測 ──
  const fieldRows = useMemo(() => {
    return FIELD_DEFS.map(({ field, labelKey }) => {
      let measured = 0
      let missing = 0
      for (const m of metrics) {
        const v = m[field]
        if (v == null || (typeof v === 'number' && !Number.isFinite(v))) missing += 1
        else measured += 1
      }
      return { field, labelKey, measured, missing }
    })
  }, [metrics])

  // TPS の「未計測 (not_measured)」件数は欠測と区別して併記する
  const tpsNotMeasured = useMemo(
    () => metrics.filter(m => m.tps_status === 'not_measured').length,
    [metrics],
  )

  // ── エラーコード別件数 + 代表メッセージ ──
  const errorRows = useMemo(() => {
    const map: Record<string, { count: number; sample: string }> = {}
    for (const m of metrics) {
      if (!m.error_code) continue
      const entry = map[m.error_code] ?? (map[m.error_code] = { count: 0, sample: '' })
      entry.count += 1
      if (!entry.sample && m.error_message) entry.sample = m.error_message
    }
    return Object.entries(map).sort((a, b) => b[1].count - a[1].count)
  }, [metrics])

  // ── 欠測サンプル時刻一覧 (新しい順・最大 100 件) ──
  const missingTimes = useMemo(() => {
    return metrics
      .filter(m => m.collection_status !== 'ok')
      .map(m => m.sampled_at || m.timestamp)
      .filter((iso): iso is string => !!iso)
      .sort((a, b) => Date.parse(b) - Date.parse(a))
      .slice(0, 100)
  }, [metrics])

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ scale: 0.95, opacity: 0, y: 15 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.95, opacity: 0, y: 15 }}
            transition={{ type: 'spring', damping: 26, stiffness: 320 }}
            className="card-puffy w-full max-w-2xl p-6 max-h-[90vh] overflow-y-auto"
            role="dialog"
            aria-modal="true"
            aria-labelledby="missing-detail-title"
          >
            <div className="mb-4 flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="rounded-xl bg-amber-100/70 dark:bg-dream-surface p-2 text-amber-500 dark:text-dream-neon-yellow">
                  <AlertTriangle size={22} />
                </div>
                <h3 id="missing-detail-title" className="font-black text-gray-800 dark:text-white text-base sm:text-lg">
                  {t('analytics.missing_modal_title')}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl p-1.5 text-gray-400 hover:bg-pastel-blue/20 dark:hover:bg-dream-bg transition-colors"
                aria-label={t('common.cancel')}
              >
                <X size={18} />
              </button>
            </div>

            {/* 収集ステータス別件数 */}
            <section className="mb-5">
              <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                {t('analytics.missing_section_status')}
              </h4>
              <div className="overflow-x-auto rounded-2xl border border-pastel-blue/30 dark:border-dream-border">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-pastel-blue/30 dark:border-dream-border text-gray-400 font-bold bg-white/60 dark:bg-dream-surface/60">
                      <th className="px-3 py-2">{t('analytics.missing_col_status')}</th>
                      <th className="px-3 py-2 text-right">{t('analytics.missing_col_count')}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-pastel-blue/20 dark:divide-dream-border font-semibold">
                    {STATUS_ORDER.filter(st => (statusCounts[st] ?? 0) > 0).map(st => (
                      <tr key={st}>
                        <td className="px-3 py-2 text-gray-700 dark:text-gray-200">
                          <span className={`inline-block w-2 h-2 rounded-full mr-2 ${st === 'ok' ? 'bg-pastel-green' : 'bg-amber-400'}`} />
                          {t(`analytics.quality_${st}`)}
                        </td>
                        <td className="px-3 py-2 text-right font-bold text-gray-900 dark:text-white">{statusCounts[st]}</td>
                      </tr>
                    ))}
                    {Object.keys(statusCounts)
                      .filter(st => !(STATUS_ORDER as readonly string[]).includes(st))
                      .map(st => (
                        <tr key={st}>
                          <td className="px-3 py-2 text-gray-700 dark:text-gray-200">
                            <span className="inline-block w-2 h-2 rounded-full mr-2 bg-gray-400" />
                            {st}
                          </td>
                          <td className="px-3 py-2 text-right font-bold text-gray-900 dark:text-white">{statusCounts[st]}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* 指標別 実測 / 欠測 */}
            <section className="mb-5">
              <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                {t('analytics.missing_section_fields')}
              </h4>
              <div className="overflow-x-auto rounded-2xl border border-pastel-blue/30 dark:border-dream-border">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-pastel-blue/30 dark:border-dream-border text-gray-400 font-bold bg-white/60 dark:bg-dream-surface/60">
                      <th className="px-3 py-2">{t('analytics.missing_col_metric')}</th>
                      <th className="px-3 py-2 text-right">{t('analytics.missing_col_measured')}</th>
                      <th className="px-3 py-2 text-right">{t('analytics.missing_col_missing')}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-pastel-blue/20 dark:divide-dream-border font-semibold">
                    {fieldRows.map(({ field, labelKey, measured, missing }) => (
                      <tr key={field}>
                        <td className="px-3 py-2 text-gray-700 dark:text-gray-200">
                          {t(labelKey)}
                          {field === 'tps' && tpsNotMeasured > 0 && (
                            <span className="ml-2 text-[10px] text-gray-400">
                              ({t('analytics.missing_not_measured')}: {tpsNotMeasured})
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2 text-right text-green-600 dark:text-dream-neon-green font-bold">{measured}</td>
                        <td className={`px-3 py-2 text-right font-bold ${missing > 0 ? 'text-amber-500' : 'text-gray-400'}`}>{missing}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* エラーコード別件数 */}
            {errorRows.length > 0 && (
              <section className="mb-5">
                <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                  {t('analytics.missing_section_errors')}
                </h4>
                <div className="overflow-x-auto rounded-2xl border border-pastel-blue/30 dark:border-dream-border">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-pastel-blue/30 dark:border-dream-border text-gray-400 font-bold bg-white/60 dark:bg-dream-surface/60">
                        <th className="px-3 py-2">{t('analytics.missing_col_error')}</th>
                        <th className="px-3 py-2 text-right">{t('analytics.missing_col_count')}</th>
                        <th className="px-3 py-2">{t('analytics.missing_col_sample')}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-pastel-blue/20 dark:divide-dream-border font-semibold">
                      {errorRows.map(([code, { count, sample }]) => (
                        <tr key={code}>
                          <td className="px-3 py-2 font-mono text-[11px] text-red-500">{code}</td>
                          <td className="px-3 py-2 text-right font-bold text-gray-900 dark:text-white">{count}</td>
                          <td className="px-3 py-2 text-gray-500 dark:text-gray-400 max-w-[16rem] truncate">{sample || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {/* 欠測サンプル時刻一覧 (新しい順・最大 100 件) */}
            {missingTimes.length > 0 && (
              <section>
                <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                  {t('analytics.missing_section_times')}
                </h4>
                <ul className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border divide-y divide-pastel-blue/20 dark:divide-dream-border max-h-56 overflow-y-auto text-xs font-semibold">
                  {missingTimes.map((iso, i) => (
                    <li key={`${iso}-${i}`} className="px-3 py-1.5 text-gray-600 dark:text-gray-300">
                      {fmtTime(iso)}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

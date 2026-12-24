'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Which records are missing in the chosen period, and why.
 * JA: 選んだ期間のうち、どの記録が抜けているかと、その理由を示す。
 */
import { useMemo, type ReactNode } from 'react'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import type { Metric } from '@/types'

interface Props {
  open: boolean
  onClose: () => void
  metrics: Metric[]
  formatIso: (iso: string | null) => string
}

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

const STATUS_ORDER = ['ok', 'partial', 'failed', 'not_running', 'unreachable'] as const

export default function MissingDataDetailModal({ open, onClose, metrics, formatIso }: Props) {
  const { t } = useI18n()
  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {}
    for (const m of metrics) {
      const st = m.collection_status || 'other'
      counts[st] = (counts[st] ?? 0) + 1
    }
    return counts
  }, [metrics])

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

  // EN: "Not measured" means the server type cannot report TPS, which is different from a lost record.
  // JA: 「計測していない」は、その種類のサーバーが TPS を出せないことを指し、記録の抜けとは区別する。
  const tpsNotMeasured = useMemo(
    () => metrics.filter(m => m.tps_status === 'not_measured').length,
    [metrics],
  )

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

  const missingTimes = useMemo(() => {
    return metrics
      .filter(m => m.collection_status !== 'ok')
      .map(m => m.sampled_at || m.timestamp)
      .filter((iso): iso is string => !!iso)
      .sort((a, b) => Date.parse(b) - Date.parse(a))
      .slice(0, 100)
  }, [metrics])

  const statuses = [...STATUS_ORDER.filter((status) => statusCounts[status]), ...Object.keys(statusCounts).filter((status) => !(STATUS_ORDER as readonly string[]).includes(status))]

  const table = (title: string, columns: string[], rows: { key: string; cells: ReactNode[] }[]) => (
    <section>
      <h3 className="mb-2 text-base font-extrabold text-gray-800 dark:text-white">{title}</h3>
      <div className="custom-scrollbar overflow-x-auto rounded-2xl border border-pastel-blue/40 dark:border-dream-border">
        <table className="w-full text-sm text-gray-800 dark:text-gray-100">
          <thead>
            <tr className="border-b border-pastel-blue/40 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
              {columns.map((column, index) => <th key={column} scope="col" className={`px-3.5 py-2 font-bold ${index === 0 ? 'text-left' : 'text-right'}`}>{column}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
            {rows.map((row) => (
              <tr key={row.key}>
                {row.cells.map((cell, index) => index === 0
                  ? <th key={index} scope="row" className="px-3.5 py-2 text-left font-semibold">{cell}</th>
                  : <td key={index} className="px-3.5 py-2 text-right tabular-nums">{cell}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )

  return (
    <Dialog open={open} onClose={onClose} size="lg" title={t('analytics.missing_modal_title')} description={t('analytics.missing_modal_desc')}>
      <div className="space-y-6">
        {table(t('analytics.missing_section_status'), [t('analytics.missing_col_status'), t('analytics.missing_col_count')], statuses.map((status) => ({
          key: status,
          cells: [(STATUS_ORDER as readonly string[]).includes(status) ? t(`analytics.quality_${status}`) : status, statusCounts[status]],
        })))}
        {table(t('analytics.missing_section_fields'), [t('analytics.missing_col_metric'), t('analytics.missing_col_measured'), t('analytics.missing_col_missing')], fieldRows.map((row) => ({
          key: row.field,
          cells: [row.field === 'tps' && tpsNotMeasured > 0 ? `${t(row.labelKey)} (${t('analytics.missing_not_measured')}: ${tpsNotMeasured})` : t(row.labelKey), row.measured, row.missing],
        })))}
        {errorRows.length > 0 && table(t('analytics.missing_section_errors'), [t('analytics.missing_col_error'), t('analytics.missing_col_sample'), t('analytics.missing_col_count')], errorRows.map(([code, row]) => ({
          key: code,
          cells: [<span key="code" className="font-mono text-xs">{code}</span>, <span key="sample" className="block max-w-64 truncate" title={row.sample}>{row.sample || '—'}</span>, row.count],
        })))}
        {missingTimes.length > 0 && (
          <section>
            <h3 className="mb-2 text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.missing_section_times')}</h3>
            <ul className="custom-scrollbar max-h-56 divide-y divide-pastel-blue/25 overflow-y-auto rounded-2xl border border-pastel-blue/40 text-sm tabular-nums text-gray-700 dark:divide-dream-border dark:border-dream-border dark:text-gray-200">
              {missingTimes.map((iso, index) => <li key={`${iso}-${index}`} className="px-3.5 py-1.5">{formatIso(iso)}</li>)}
            </ul>
          </section>
        )}
      </div>
    </Dialog>
  )
}

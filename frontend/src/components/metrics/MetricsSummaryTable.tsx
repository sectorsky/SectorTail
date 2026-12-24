'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Latest state of every server in one table. Choosing a row shows that server.
 * JA: すべてのサーバーの最新の状態を 1 つの表で示す。行を選ぶと、そのサーバーを表示する。
 */
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { formatCount, formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import type { ServerSummaryItem } from '@/types'

interface Props {
  items: ServerSummaryItem[]
  formatIso: (iso: string | null) => string
  onSelect: (serverId: string) => void
}

const STATE_KEYS = ['running', 'starting', 'stopping', 'stopped', 'crashed', 'unreachable', 'lost', 'unknown']
const COLUMNS = ['status', 'players', 'tps', 'cpu', 'memory', 'alerts', 'updated', 'missing'] as const

export default function MetricsSummaryTable({ items, formatIso, onSelect }: Props) {
  const { t } = useI18n()
  const orDash = (text: string) => text || '—'
  return (
    <SectionCard title={t('analytics.summary_title')}>
      <div className="custom-scrollbar overflow-x-auto">
        <table className="w-full min-w-[46rem] text-sm text-gray-800 dark:text-gray-100">
          <thead>
            <tr className="border-b border-pastel-blue/40 text-left text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
              <th scope="col" className="px-2 py-2 font-bold">{t('analytics.summary_server')}</th>
              {COLUMNS.map((column) => <th key={column} scope="col" className="px-2 py-2 font-bold">{t(`analytics.summary_${column}`)}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
            {items.map((item) => {
              const latest = item.latest
              return (
                <tr key={item.server_id}>
                  <th scope="row" className="px-2 py-2 text-left">
                    <button type="button" onClick={() => onSelect(item.server_id)} className="min-h-8 text-left font-bold text-blue-700 hover:underline dark:text-dream-neon-blue">{item.display_name || item.name}</button>
                  </th>
                  <td className="px-2 py-2">{t(`analytics.state_${STATE_KEYS.includes(item.status) ? item.status : 'unknown'}`)}</td>
                  <td className="px-2 py-2 tabular-nums">{latest?.player_count == null ? '—' : latest.player_max != null ? `${latest.player_count} / ${latest.player_max}` : formatCount(latest.player_count)}</td>
                  <td className="px-2 py-2 tabular-nums">{orDash(formatTps(latest?.tps))}</td>
                  <td className="px-2 py-2 tabular-nums">{orDash(formatPercent(latest?.cpu_percent))}</td>
                  <td className="px-2 py-2 tabular-nums">{orDash(formatMb(latest?.memory_mb))}</td>
                  <td className="px-2 py-2">{item.threshold_alerts.length === 0 ? '—' : <span className="font-bold text-amber-800 dark:text-dream-neon-yellow">{item.threshold_alerts.map((alert) => t(`analytics.alert_${alert}`)).join(t('ui.list_separator'))}</span>}</td>
                  <td className="px-2 py-2 tabular-nums">{formatIso(item.last_sampled_at)}</td>
                  <td className="px-2 py-2">{item.data_missing && item.data_missing_reason ? t(`analytics.summary_${item.data_missing_reason}`) : t('analytics.summary_missing_no')}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </SectionCard>
  )
}

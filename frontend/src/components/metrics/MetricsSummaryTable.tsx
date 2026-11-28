'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Multi-server summary table summarizing latest CPU, RAM, TPS, player counts, and alert states.
 * JA: 各サーバーの最新 CPU、メモリ、TPS、プレイヤー数、およびアラート状態を一覧表示するサマリーテーブル。
 */

import type { ServerSummaryItem } from '@/types'
import { formatCount, formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import { MetricFieldIcon } from '@/components/icons/semanticIcons'

/**
 * EN: Overview table displaying latest system status, resource metrics, and alert triggers across servers.
 * JA: 複数サーバーの最新稼働状態、リソース使用量、およびアラート状態を一覧表示する概要テーブル。
 */

interface Props {
  items: ServerSummaryItem[]
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
  onSelect: (serverId: string) => void
}

const STATE_KEYS = ['running', 'starting', 'stopping', 'stopped', 'crashed', 'unreachable', 'lost', 'unknown']

export default function MetricsSummaryTable({ items, t, fmtTime, onSelect }: Props) {
  const stateLabel = (s: string) =>
    STATE_KEYS.includes(s) ? t(`analytics.state_${s}`) : t('analytics.state_unknown')
  const missingLabel = (reason: string | null) =>
    reason ? t(`analytics.summary_${reason}`) : t('analytics.summary_missing_no')
  const cell = (v: string) => v || t('analytics.not_measured')

  return (
    <div className="card-puffy p-6 min-w-0">
      <h2 className="font-black text-gray-800 dark:text-white mb-4 flex items-center gap-2">
        <MetricFieldIcon i18nKey="analytics.summary_title" size={18} />
        <span>{t('analytics.summary_title')}</span>
      </h2>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="text-left text-xs font-black text-gray-400">
              <th className="px-2 py-2">{t('analytics.summary_server')}</th>
              <th className="px-2 py-2">{t('analytics.summary_status')}</th>
              <th className="px-2 py-2">{t('analytics.summary_cpu')}</th>
              <th className="px-2 py-2">{t('analytics.summary_memory')}</th>
              <th className="px-2 py-2">{t('analytics.summary_tps')}</th>
              <th className="px-2 py-2">{t('analytics.summary_players')}</th>
              <th className="px-2 py-2">{t('analytics.summary_alerts')}</th>
              <th className="px-2 py-2">{t('analytics.summary_updated')}</th>
              <th className="px-2 py-2">{t('analytics.summary_missing')}</th>
            </tr>
          </thead>
          <tbody>
            {items.map(item => {
              const m = item.latest
              return (
                <tr
                  key={item.server_id}
                  className="cursor-pointer border-t border-pastel-blue/20 hover:bg-pastel-blue/10 dark:border-dream-border"
                  onClick={() => onSelect(item.server_id)}
                >
                  <td className="px-2 py-2 font-bold text-gray-800 dark:text-white">
                    {item.display_name || item.name}
                  </td>
                  <td className="px-2 py-2 font-semibold">{stateLabel(item.status)}</td>
                  <td className="px-2 py-2">{cell(formatPercent(m?.cpu_percent))}</td>
                  <td className="px-2 py-2">{cell(formatMb(m?.memory_mb))}</td>
                  <td className="px-2 py-2">{cell(formatTps(m?.tps))}</td>
                  <td className="px-2 py-2">
                    {m?.player_count == null
                      ? t('analytics.not_measured')
                      : m.player_max != null
                        ? `${m.player_count}/${m.player_max}`
                        : formatCount(m.player_count)}
                  </td>
                  <td className="px-2 py-2">
                    {item.threshold_alerts.length === 0
                      ? t('analytics.alert_none')
                      : (
                        <span className="font-semibold text-amber-500">
                          {item.threshold_alerts.map(a => t(`analytics.alert_${a}`)).join(', ')}
                        </span>
                      )}
                  </td>
                  <td className="px-2 py-2">{fmtTime(item.last_sampled_at)}</td>
                  <td className={`px-2 py-2 font-semibold ${item.data_missing ? 'text-amber-500' : ''}`}>
                    {item.data_missing ? missingLabel(item.data_missing_reason) : t('analytics.summary_missing_no')}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

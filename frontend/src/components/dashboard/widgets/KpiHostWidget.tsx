'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dashboard KPI summary and host resource sparkline widget displaying live counts and 15-minute host trends.
 * JA: 稼働サーバー数・オンライン総数・ホストリソース使用率と直近推移スパークラインを表示する KPI ウィジェット。
 */

import Link from 'next/link'
import { Cpu, HardDrive, MemoryStick, Server, Users } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardHostSnapshot, DashboardKpiHostData, DashboardWidgetWidth } from '@/types'

interface KpiHostWidgetProps {
  data?: DashboardKpiHostData
  widgetWidth?: DashboardWidgetWidth
}

function Sparkline({
  values,
  colorClass,
}: {
  values: number[]
  colorClass: string
}) {
  if (values.length < 2) {
    return null
  }
  const width = 120
  const height = 28
  const stepX = width / Math.max(1, values.length - 1)
  const points = values
    .map((val, idx) => {
      const clamped = Math.max(0, Math.min(100, val))
      const x = (idx * stepX).toFixed(1)
      const y = (height - 2 - (clamped / 100) * (height - 4)).toFixed(1)
      return `${x},${y}`
    })
    .join(' ')

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={`w-full h-5 sm:h-7 overflow-visible ${colorClass}`}
      aria-hidden="true"
    >
      <polyline
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  )
}

function buildTrendSeries(
  history: DashboardHostSnapshot[],
  picker: (item: DashboardHostSnapshot) => number,
): number[] {
  return history.slice(-30).map((item) => picker(item))
}

/**
 * EN: Render unified operational KPIs and host resource sparklines without duplicate progress bars.
 * JA: 重複のない運用 KPI カード群とメモリ内ホスト推移スパークラインを描画する。
 */
export default function KpiHostWidget({ data, widgetWidth = 'full' }: KpiHostWidgetProps) {
  const { t } = useI18n()
  const host = data?.host
  const history = data?.history ?? []
  const runningServers = data?.running_servers ?? 0
  const totalServers = data?.total_servers ?? 0
  const onlinePlayersTotal = data?.online_players_total ?? 0

  const cpuSeries = buildTrendSeries(history, (h) => h.cpu_percent)
  const memSeries = buildTrendSeries(history, (h) => h.memory_percent)
  const diskSeries = buildTrendSeries(history, (h) => h.disk_percent)

  const cards = [
    {
      key: 'servers',
      href: '/servers',
      icon: Server,
      label: t('dashboard.running_servers'),
      value: `${runningServers}/${totalServers}`,
      sub: `${onlinePlayersTotal} ${t('dashboard.total_online_players')}`,
      subIcon: Users,
      iconBg: 'bg-gradient-to-br from-pastel-blue to-blue-400 dark:from-dream-neon-blue dark:to-blue-500',
      series: [] as number[],
      lineClass: 'text-blue-500 dark:text-dream-neon-blue',
    },
    {
      key: 'cpu',
      href: '/analytics',
      icon: Cpu,
      label: t('dashboard.cpu_usage'),
      value: `${(host?.cpu_percent ?? 0).toFixed(1)}%`,
      sub:
        cpuSeries.length >= 2
          ? t('dashboard.recent_samples', { count: cpuSeries.length })
          : t('dashboard.host_waiting'),
      subIcon: null,
      iconBg: 'bg-gradient-to-br from-pastel-pink to-pink-400 dark:from-dream-neon-pink dark:to-pink-500',
      series: cpuSeries,
      lineClass: 'text-pink-500 dark:text-dream-neon-pink',
    },
    {
      key: 'memory',
      href: '/analytics',
      icon: MemoryStick,
      label: t('dashboard.memory_usage'),
      value: `${(host?.memory_percent ?? 0).toFixed(1)}%`,
      sub: `${((host?.memory_used_mb ?? 0) / 1024).toFixed(1)} / ${((host?.memory_total_mb ?? 0) / 1024).toFixed(1)} GB`,
      subIcon: null,
      iconBg: 'bg-gradient-to-br from-pastel-purple to-purple-400 dark:from-dream-neon-purple dark:to-purple-500',
      series: memSeries,
      lineClass: 'text-purple-500 dark:text-dream-neon-purple',
    },
    {
      key: 'disk',
      href: '/analytics',
      icon: HardDrive,
      label: t('dashboard.disk_usage'),
      value: `${(host?.disk_percent ?? 0).toFixed(1)}%`,
      sub: `${(host?.disk_used_gb ?? 0).toFixed(1)} / ${(host?.disk_total_gb ?? 0).toFixed(1)} GB`,
      subIcon: null,
      iconBg: 'bg-gradient-to-br from-pastel-green to-green-400 dark:from-dream-neon-green dark:to-emerald-500',
      series: diskSeries,
      lineClass: 'text-emerald-500 dark:text-dream-neon-green',
    },
  ]

  // EN: Keep 2 columns on mobile and half-width slots; expand to 4 columns on desktop full-width views.
  // JA: スマホおよび半幅配置時は 2×2 グリッドを維持し、デスクトップ全幅表示時のみ 4 列へ拡張する。
  const gridColsClass =
    widgetWidth === 'half' ? 'grid grid-cols-2 gap-2.5 sm:gap-4' : 'grid grid-cols-2 xl:grid-cols-4 gap-2.5 sm:gap-4'

  return (
    <div className={gridColsClass}>
      {cards.map((card) => {
        const Icon = card.icon
        const SubIcon = card.subIcon
        return (
          <Link
            key={card.key}
            href={card.href}
            className="card-puffy p-3 sm:p-4 flex flex-col justify-between gap-2 sm:gap-3 min-w-0 hover:scale-[1.01] transition-transform"
          >
            <div className="flex items-center gap-2 sm:gap-3.5 min-w-0">
              <div
                className={`w-8 h-8 sm:w-11 sm:h-11 rounded-xl sm:rounded-2xl flex items-center justify-center shadow-btn shrink-0 ${card.iconBg}`}
              >
                <Icon className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
              </div>
              <div className="min-w-0">
                <p className="text-[11px] sm:text-xs font-bold text-gray-500 dark:text-gray-400 truncate">
                  {card.label}
                </p>
                <p className="text-lg sm:text-2xl font-black text-gray-800 dark:text-white leading-tight truncate">
                  {card.value}
                </p>
              </div>
            </div>

            {card.series.length >= 2 && <Sparkline values={card.series} colorClass={card.lineClass} />}

            <div className="flex items-center gap-1 sm:gap-1.5 text-[11px] sm:text-xs font-semibold text-gray-500 dark:text-gray-400 min-w-0">
              {SubIcon && <SubIcon size={13} className="shrink-0 text-gray-400 dark:text-dream-neon-blue" />}
              <span className="truncate">{card.sub}</span>
            </div>
          </Link>
        )
      })}
    </div>
  )
}

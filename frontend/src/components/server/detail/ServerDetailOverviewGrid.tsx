'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive KPI overview card grid displaying server CPU, memory, port, players, uptime, and last start time.
 * JA: サーバーの CPU・メモリ・ポート・人数・連続稼働時間・最終起動日時を表示する概要 KPI グリッド。
 */
import { Calendar, Clock, Cpu, MemoryStick, Network, Users } from 'lucide-react'
import {
  formatMemoryValue,
  formatUptime,
  parseJvmMemoryToMb,
  splitLastStartedLabel,
  toFullDateTimeLabel,
} from '@/lib/serverDetailFormat'
import { cn } from '@/lib/utils'
import type { MinecraftServer, ServerStatusInfo } from '@/types'

const INFO_ICONS = {
  cpu: Cpu,
  memory: MemoryStick,
  port: Network,
  players: Users,
  uptime: Clock,
  calendar: Calendar,
} as const
type InfoIconName = keyof typeof INFO_ICONS

function InfoCard({
  icon,
  label,
  value,
  subValue,
  tooltip,
  sameSizeSub,
  compact = false,
  className,
}: {
  icon: InfoIconName
  label: string
  value: string
  subValue?: string
  tooltip?: string
  sameSizeSub?: boolean
  compact?: boolean
  className?: string
}) {
  const Icon = INFO_ICONS[icon]
  return (
    <div
      className={cn(
        'flex select-text items-center rounded-xl border border-dashed border-pastel-blue/50 bg-white/40 dark:border-dream-border/70 dark:bg-dream-bg/40',
        compact ? 'gap-2.5 px-3 py-2.5' : 'gap-3 px-4 py-3',
        className,
      )}
      title={tooltip}
      aria-label={tooltip || `${label}: ${value}${subValue ? ` ${subValue}` : ''}`}
    >
      <div
        className={cn(
          'flex shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-pastel-blue/70 to-pastel-pink/70 text-gray-700 dark:text-white/90',
          compact ? 'h-9 w-9' : 'h-10 w-10',
        )}
      >
        <Icon size={compact ? 16 : 18} />
      </div>
      <div className="min-w-0 flex-1 text-left">
        <p className={cn('truncate font-bold text-gray-500 dark:text-gray-400', compact ? 'text-[11px]' : 'text-xs')}>
          {label}
        </p>
        <p className={cn('break-words font-black leading-tight text-gray-700 dark:text-white', compact ? 'text-sm' : 'text-base')}>
          {value}
        </p>
        {subValue && (
          <p
            className={cn(
              sameSizeSub
                ? 'break-words font-black leading-tight text-gray-700 dark:text-white'
                : 'mt-0.5 break-words font-semibold leading-tight text-gray-500 dark:text-gray-400',
              compact ? (sameSizeSub ? 'text-sm' : 'text-[11px]') : sameSizeSub ? 'text-base' : 'text-xs',
            )}
          >
            {subValue}
          </p>
        )}
      </div>
    </div>
  )
}

interface ServerDetailOverviewGridProps {
  server: MinecraftServer
  liveStatus: ServerStatusInfo | null
  nowTick: number
  timezone: string
  locale: string
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Computes six localized KPI summary tiles and renders horizontal mobile + grid desktop layouts.
 * JA: 6 つの基本メトリクスカードを算出し、モバイル横スクロールおよびデスクトップグリッドを描画。
 */
export default function ServerDetailOverviewGrid({
  server,
  liveStatus,
  nowTick,
  timezone,
  locale,
  t,
}: ServerDetailOverviewGridProps) {
  const isBedrock = server.server_type === 'bedrock'
  const uptimeNow = (() => {
    if (!liveStatus || liveStatus.status !== 'running') return 0
    const base = liveStatus.uptime_seconds ?? 0
    const fetchedAt = liveStatus.fetchedAt ?? 0
    return fetchedAt ? base + Math.max(0, Math.floor((nowTick - fetchedAt) / 1000)) : base
  })()

  const portV4 = server.port
  const portV6 = server.port_secondary ?? server.port + 1
  const lastStartedIso = liveStatus?.last_started_at ?? server.last_started_at ?? ''
  const lastStartedSplit = splitLastStartedLabel(lastStartedIso, timezone, locale, t)
  const lastStartedTooltip = lastStartedIso ? toFullDateTimeLabel(lastStartedIso, timezone, locale) : ''
  const curMem = formatMemoryValue(liveStatus ? liveStatus.memory_mb : null)
  const maxMem = formatMemoryValue(parseJvmMemoryToMb(server.max_memory))

  const infoItems: { icon: InfoIconName; label: string; value: string; subValue?: string; tooltip?: string; sameSizeSub?: boolean }[] = [
    {
      icon: 'cpu',
      label: t('server_detail.cpu_usage'),
      value: t('server_detail.cpu_value', { value: (liveStatus?.cpu ?? 0).toFixed(1) }),
    },
    {
      icon: 'memory',
      label: t('server_detail.memory_usage'),
      value: t('server_detail.memory_usage_value_v2', {
        current: t('server_detail.memory_value_with_unit', { value: curMem.value, unit: curMem.unit }),
        max: t('server_detail.memory_value_with_unit', { value: maxMem.value, unit: maxMem.unit }),
      }),
    },
    {
      icon: 'port',
      label: t('server_detail.port'),
      value: String(portV4),
      subValue: isBedrock ? t('server_detail.port_v4_v6', { v4: portV4, v6: portV6 }) : undefined,
    },
    {
      icon: 'players',
      label: t('server_detail.players'),
      value:
        liveStatus && liveStatus.status === 'running' && liveStatus.online_players != null
          ? t('server_detail.players_value', { online: liveStatus.online_players, max: liveStatus.max_players ?? '—' })
          : t('server_detail.players_unknown', { max: liveStatus?.max_players ?? '—' }),
    },
    {
      icon: 'uptime',
      label: t('server_detail.uptime'),
      value: liveStatus && liveStatus.status === 'running' ? formatUptime(uptimeNow, t) : t('server_detail.uptime_none'),
    },
    {
      icon: 'calendar',
      label: t('server_detail.last_started_at'),
      value: lastStartedIso ? lastStartedSplit.date : t('server_detail.last_started_never'),
      subValue: lastStartedIso ? lastStartedSplit.time : undefined,
      tooltip: lastStartedTooltip || undefined,
      sameSizeSub: true,
    },
  ]

  return (
    <div className="mt-4 sm:mt-5">
      <div className="sm:hidden -mx-2 overflow-x-auto px-2 pb-1 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
        <div className="flex snap-x snap-mandatory gap-2">
          {infoItems.map(item => (
            <InfoCard key={item.label} {...item} compact className="min-w-[152px] snap-start" />
          ))}
        </div>
      </div>
      <div className="hidden gap-3 sm:grid sm:grid-cols-2 lg:grid-cols-3">
        {infoItems.map(item => (
          <InfoCard key={item.label} {...item} />
        ))}
      </div>
    </div>
  )
}

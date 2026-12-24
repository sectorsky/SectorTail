'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Answers "how is the server right now?" in one sentence, followed by the few figures behind it.
 * JA: 「サーバーはいまどうなっているか」を 1 文で答え、その根拠になる数値を添える。
 */
import { Activity, Clock, Gauge, Users } from 'lucide-react'
import Tooltip from '@/components/Tooltip'
import SectionCard from '@/components/ui/SectionCard'
import { formatUptime } from '@/lib/serverDetailFormat'
import { LOAD_LEVEL_TEXT, serverLoadLevel } from '@/lib/serverLoad'
import { cn } from '@/lib/utils'
import type { Metric, MinecraftServer, ServerStatusInfo } from '@/types'

interface ServerNowCardProps {
  server: MinecraftServer
  live: ServerStatusInfo | null
  latest: Metric | undefined
  nowTick: number
  t: (key: string, params?: Record<string, string | number>) => string
}

function sentence(server: MinecraftServer, players: number | null, t: ServerNowCardProps['t']): string {
  if (server.status !== 'running') return t(`overview.now.${['starting', 'stopping', 'crashed', 'lost'].includes(server.status) ? server.status : 'stopped'}`)
  if (players === null) return t('overview.now.running')
  return players > 0 ? t('overview.now.running_players', { count: players }) : t('overview.now.running_empty')
}

export default function ServerNowCard({ server, live, latest, nowTick, t }: ServerNowCardProps) {
  const running = server.status === 'running' && live?.status === 'running'
  const players = running ? live.online_players ?? null : null
  const uptime = running ? (live.uptime_seconds ?? 0) + Math.max(0, Math.floor((nowTick - (live.fetchedAt ?? nowTick)) / 1000)) : 0
  const level = running ? serverLoadLevel(latest?.tps, latest?.mspt) : null
  const loadDetail = [
    latest?.tps != null ? `TPS ${latest.tps.toFixed(1)}` : '',
    latest?.mspt != null ? `MSPT ${latest.mspt.toFixed(1)}` : '',
  ].filter(Boolean).join(' / ')

  const tiles = [
    { key: 'players', icon: Users, label: t('overview.now.players_label'), value: players === null ? '—' : live?.max_players ? `${players} / ${live.max_players}` : String(players) },
    { key: 'uptime', icon: Clock, label: t('overview.now.uptime_label'), value: running ? formatUptime(uptime, t) : '—' },
    {
      key: 'load',
      icon: Gauge,
      label: t('load.title'),
      value: level ? t(`load.${level}`) : '—',
      detail: level ? loadDetail : '',
      tone: level ? LOAD_LEVEL_TEXT[level] : '',
      hint: t('load.hint'),
    },
  ]

  return (
    <SectionCard title={t('overview.now.title')} icon={Activity}>
      <p className="text-base font-bold leading-relaxed text-gray-800 dark:text-white sm:text-lg">{sentence(server, players, t)}</p>
      <div className="@container">
        <dl className="grid gap-2.5 @min-[30rem]:grid-cols-3">
          {tiles.map(({ key, icon: Icon, label, value, detail, tone, hint }) => (
            <div key={key} className="flex items-center gap-3 rounded-2xl surface-inset px-4 py-3 @min-[30rem]:block @min-[30rem]:space-y-1">
              <dt className="flex min-w-0 flex-1 items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
                <Icon size={16} aria-hidden="true" className="shrink-0" />
                <span className="min-w-0">{label}</span>
                {hint && <Tooltip text={hint} />}
              </dt>
              <dd className={cn('text-right text-lg font-extrabold text-gray-800 dark:text-white @min-[30rem]:text-left', tone)}>
                {value}
                {detail && <span className="block text-xs font-bold text-gray-500 dark:text-gray-300">{detail}</span>}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </SectionCard>
  )
}

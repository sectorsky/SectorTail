'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared notification type icon and server identification badge components.
 * JA: 通知センターおよび通知一覧で共有する種別アイコン・サーバー識別バッジコンポーネント。
 */

import Link from 'next/link'
import {
  AlertCircle, Archive, Bell, BellRing, Calendar, Download, Globe, Server, ShieldAlert,
} from 'lucide-react'

/**
 * EN: Render semantic icon matching the notification category type.
 * JA: 通知種別に対応するセマンティックアイコンを描画する。
 */
export function NotificationTypeIcon({ type }: { type: string }) {
  switch (type) {
    case 'backup': return <Archive size={14} className="shrink-0 text-purple-500" />
    case 'restore': return <Download size={14} className="shrink-0 text-blue-500" />
    case 'automation':
    case 'automation_skipped':
    case 'automation_confirmation': return <Calendar size={14} className="shrink-0 text-yellow-500" />
    case 'server': return <Server size={14} className="shrink-0 text-green-500" />
    case 'server_auto_start': return <Server size={14} className="shrink-0 text-amber-500" />
    case 'server_crash': return <AlertCircle size={14} className="shrink-0 text-red-500" />
    case 'world_reset': return <Globe size={14} className="shrink-0 text-emerald-500" />
    case 'file': return <Download size={14} className="shrink-0 text-indigo-500" />
    case 'security': return <ShieldAlert size={14} className="shrink-0 text-amber-500" />
    case 'alert': return <BellRing size={14} className="shrink-0 text-rose-500" />
    case 'import': return <Archive size={14} className="shrink-0 text-teal-500" />
    default: return <Bell size={14} className="shrink-0 text-gray-500" />
  }
}

/**
 * EN: Render clickable server pill badge identifying which server emitted a notification.
 * JA: 通知の対象サーバーを一目で識別できるクリック可能なサーバー名ピルバッジを描画する。
 */
export function NotificationServerBadge({
  serverId,
  serverName,
  onNavigateClick,
  surfaceTone = 'light',
}: {
  serverId?: string | null
  serverName: string
  onNavigateClick?: () => void
  surfaceTone?: 'light' | 'nested'
}) {
  if (!serverName) return null
  const darkSurface = surfaceTone === 'nested'
    ? 'dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-border/40'
    : 'dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-border/40'
  const baseCls = `inline-flex shrink-0 items-center gap-1 rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-bold text-gray-600 shadow-sm ${darkSurface}`

  if (serverId) {
    return (
      <Link
        href={`/servers/${serverId}`}
        onClick={(ev) => {
          ev.stopPropagation()
          onNavigateClick?.()
        }}
        className={`${baseCls} hover:bg-pastel-blue/20`}
      >
        <Server size={11} className="shrink-0 text-pastel-blue dark:text-dream-neon-blue" />
        <span className="truncate">{serverName}</span>
      </Link>
    )
  }

  return (
    <span className={baseCls}>
      <Server size={11} className="shrink-0 text-pastel-blue dark:text-dream-neon-blue" />
      <span className="truncate">{serverName}</span>
    </span>
  )
}

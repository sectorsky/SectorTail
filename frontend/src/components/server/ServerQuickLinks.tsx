'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server quick navigation cards routing to console, logs, files, backups, automation, players, and map.
 * JA: コンソール、ログ、ファイル、バックアップ、オートメーション、プレイヤー、およびマップへ誘導するクイックリンクカード群。
 */

import Link from 'next/link'
import { motion } from 'framer-motion'
import { Archive, Calendar, FileText, FolderOpen, Map, Package, Settings, Terminal, Users } from 'lucide-react'

import { cn } from '@/lib/utils'
import { isPluginCapableProxy, isProxyServerType } from '@/lib/serverTypes'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

interface Props {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
  // EN: Optional live map URL configured in server settings.
  // JA: サーバー設定で登録されたマップ URL。
  dynmapUrl?: string
  // EN: Server edition type used to adjust applicable navigation items.
  // JA: 対象機能の該当性に応じてナビゲーションリンクを調整するためのサーバー種別。
  serverType?: string
}

const LINKS = [
  { key: 'console',   icon: Terminal,   color: 'from-blue-400 to-cyan-400',     perm: PERM.CONSOLE_READ },
  { key: 'logs',      icon: FileText,   color: 'from-sky-400 to-indigo-400',    perm: PERM.CONSOLE_READ },
  { key: 'files',     icon: FolderOpen, color: 'from-yellow-400 to-orange-400', perm: PERM.FILE_READ },
  { key: 'mods',      icon: Package,    color: 'from-pink-400 to-rose-400',     perm: PERM.FILE_READ },
  { key: 'backup',    icon: Archive,    color: 'from-purple-400 to-pink-400',   perm: PERM.BACKUP_READ },
  { key: 'automation', icon: Calendar,   color: 'from-yellow-400 to-amber-400',  perm: PERM.AUTOMATION_READ },
  { key: 'players',   icon: Users,      color: 'from-green-400 to-teal-400',    perm: PERM.PLAYER_READ },
  { key: 'settings',  icon: Settings,   color: 'from-gray-400 to-slate-400',    perm: PERM.SERVER_SETTINGS_READ },
] as const

export default function ServerQuickLinks({ serverId, t, dynmapUrl, serverType }: Props) {
  const { hasPermission, hasServerPermission } = useAuth()
  const href = (key: string) => `/servers/${serverId}/${key === 'automation' ? 'automation' : key}`
  const label = (key: string) => (key === 'automation' ? t('nav.automation') : t(`server_detail.link_${key}`))
  const isProxy = isProxyServerType(serverType)
  const allowProxyPlugins = isPluginCapableProxy(serverType)
  // EN: Filter navigation links by permission and edition applicability while allowing plugins on Velocity/BungeeCord/WaterdogPE.
  // JA: 権限とエディション適合性に応じてリンクを抽出し、Velocity/BungeeCord/WaterdogPE のプラグイン管理を許可する。
  const visibleLinks = LINKS.filter(({ key, perm }) => {
    if (key === 'mods') {
      if ((isProxy && !allowProxyPlugins) || !hasPermission(PERM.MENU_MODS_READ)) return false
    }
    return hasServerPermission(perm, serverId)
  })
  // EN: Render external map quick link only when dynmap_url is configured with a safe http/https scheme.
  // JA: dynmap_url が設定されており、安全な http/https スキームの場合のみ外部マップリンクを表示する。
  const mapUrl = (dynmapUrl || '').trim()
  const isSafeUrl = (target: string): boolean => {
    try {
      const parsed = new URL(target)
      return parsed.protocol === 'http:' || parsed.protocol === 'https:'
    } catch {
      return false
    }
  }
  const safeMapUrl = mapUrl && isSafeUrl(mapUrl) ? mapUrl : null

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-[repeat(auto-fit,minmax(124px,1fr))]">
      {visibleLinks.map(({ key, icon: Icon, color }) => (
        <Link key={key} href={href(key)}>
          <motion.div whileHover={{ y: -3, scale: 1.03 }} whileTap={{ scale: 0.97 }} className="card-puffy flex cursor-pointer flex-col items-center gap-2 p-4 text-center">
            <div className={cn('flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br shadow-btn', color)}>
              <Icon size={18} className="text-white" />
            </div>
            <span className="text-xs font-black text-gray-600 dark:text-gray-300">{label(key)}</span>
          </motion.div>
        </Link>
      ))}
      {/* EN: External web map (Dynmap/BlueMap) quick link opened in a new tab.
          JA: 別タブで開く外部Webマップ（Dynmap/BlueMap）クイックリンク。 */}
      {safeMapUrl && (
        <a href={safeMapUrl} target="_blank" rel="noopener noreferrer">
          <motion.div whileHover={{ y: -3, scale: 1.03 }} whileTap={{ scale: 0.97 }} className="card-puffy flex cursor-pointer flex-col items-center gap-2 p-4 text-center">
            <div className={cn('flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br shadow-btn', 'from-emerald-400 to-sky-400')}>
              <Map size={18} className="text-white" />
            </div>
            <span className="text-xs font-black text-gray-600 dark:text-gray-300">{t('server_detail.link_map')}</span>
          </motion.div>
        </a>
      )}
    </div>
  )
}

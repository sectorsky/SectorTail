'use client'
/**
 * ServerQuickLinks
 *
 * [今回改修: サーバー機能単位の詳細権限制御]
 *   各機能リンク (コンソール / ファイル / バックアップ / スケジューラ /
 *   プレイヤー / 設定) に permission key を割り当て、権限を持たない
 *   リンクは表示しない (サーバー詳細タブの表示制御)。
 *   UI 上の制御であり、最終的な強制はバックエンド API 側で行われる。
 *
 * [今回改修: Dynmap クイックリンク追加]
 *   サーバーに dynmap_url が設定されている場合、「マップ (Dynmap/BlueMap)」の
 *   クイックリンクを追加表示し、クリックで別タブ (target="_blank") で開く。
 *   未設定の場合は従来通り非表示 (設定画面でのみ URL を管理する)。
 */
import Link from 'next/link'
import { motion } from 'framer-motion'
import { Archive, Calendar, FolderOpen, Map, Settings, Terminal, Users, Package } from 'lucide-react'

import { cn } from '@/lib/utils'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

interface Props {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
  // [今回改修] サーバー設定画面で登録された Dynmap/BlueMap の URL。
  // 設定済みの場合のみ「マップ」クイックリンクを表示する。
  dynmapUrl?: string
}

const LINKS = [
  { key: 'console',   icon: Terminal,   color: 'from-blue-400 to-cyan-400',     perm: PERM.CONSOLE_READ },
  { key: 'files',     icon: FolderOpen, color: 'from-yellow-400 to-orange-400', perm: PERM.FILE_READ },
  { key: 'mods',      icon: Package,    color: 'from-pink-400 to-rose-400',     perm: PERM.FILE_READ },
  { key: 'backup',    icon: Archive,    color: 'from-purple-400 to-pink-400',   perm: PERM.BACKUP_READ },
  { key: 'scheduler', icon: Calendar,   color: 'from-yellow-400 to-amber-400',  perm: PERM.SCHEDULER_READ },
  { key: 'players',   icon: Users,      color: 'from-green-400 to-teal-400',    perm: PERM.PLAYER_READ },
  { key: 'settings',  icon: Settings,   color: 'from-gray-400 to-slate-400',    perm: PERM.SERVER_SETTINGS_READ },
] as const

export default function ServerQuickLinks({ serverId, t, dynmapUrl }: Props) {
  const { hasServerPermission } = useAuth()
  const href = (key: string) => `/servers/${serverId}/${key === 'scheduler' ? 'scheduler' : key}`
  const label = (key: string) => (key === 'scheduler' ? t('nav.scheduler') : t(`server_detail.link_${key}`))
  // [今回追加] 権限を持つリンクのみ表示する (タブの非表示化)。
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const visibleLinks = LINKS.filter(({ perm }) => hasServerPermission(perm, serverId))
  // [今回改修] dynmap_url が設定されている場合のみマップリンクを表示する。
  const mapUrl = (dynmapUrl || '').trim()

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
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
      {/* [今回改修] マップ (Dynmap/BlueMap) クイックリンク。
          外部 URL のためアプリ内遷移 (next/link) ではなく
          target="_blank" の <a> タグとしてレンダリングし、別タブで開く。
          ラベルは i18n キー server_detail.link_map を使用 (ja/en 対応)。 */}
      {mapUrl && (
        <a href={mapUrl} target="_blank" rel="noopener noreferrer">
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

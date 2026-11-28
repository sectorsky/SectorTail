'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Reusable sidebar navigation link with active styling, background task badge, and update notification badge.
 * JA: アクティブ強調、バックグラウンドタスク数バッジ、および更新通知バッジを備えた共通サイドバーリンク。
 */
import Link from 'next/link'
import { motion, AnimatePresence } from 'framer-motion'
import { Sparkles } from 'lucide-react'
import { isNavItemActive, type NavItem } from '@/components/layout/sidebarNavConfig'

function TaskBadge({ count }: { count: number }) {
  if (count === 0) return null
  return (
    <motion.span
      key={count}
      initial={{ scale: 0.5, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      exit={{ scale: 0.5, opacity: 0 }}
      transition={{ type: 'spring', damping: 15, stiffness: 400 }}
      className="flex-shrink-0 min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-black leading-none flex items-center justify-center bg-gradient-to-br from-pastel-blue to-pastel-pink text-white shadow-btn animate-pulse"
    >
      {count > 9 ? '9+' : count}
    </motion.span>
  )
}

interface SidebarNavLinkProps {
  item: NavItem
  pathname: string
  allHrefs: string[]
  onClick?: () => void
  label: string
  taskCount?: number
  hasUpdate?: boolean
  updateBadgeLabel?: string
}

/**
 * EN: Renders an individual sidebar route link and triggers the transition overlay when switching routes.
 * JA: 個別のサイドバー遷移リンクを描画し、別ルートへの遷移時に遷移オーバーレイを起動。
 */
export function SidebarNavLink({
  item,
  pathname,
  allHrefs,
  onClick,
  label,
  taskCount = 0,
  hasUpdate = false,
  updateBadgeLabel = '',
}: SidebarNavLinkProps) {
  const active = isNavItemActive(item.href, allHrefs, pathname)

  const handleClick = () => {
    if (!active) {
      window.dispatchEvent(new CustomEvent('navigation-start'))
    }
    onClick?.()
  }

  return (
    <Link
      href={item.href}
      onClick={handleClick}
      className={`flex items-center gap-3 px-4 py-2.5 rounded-2xl font-bold text-sm transition-all ${
        active
          ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-puffy'
          : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
      }`}
    >
      <item.icon size={18} className={active ? 'text-blue-700' : ''} />
      <span className="flex-1 min-w-0 truncate">{label}</span>
      <AnimatePresence>
        {item.showTaskBadge && taskCount > 0 && <TaskBadge count={taskCount} />}
        {item.showUpdateBadge && hasUpdate && (
          <motion.span
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.6, opacity: 0 }}
            transition={{ type: 'spring', damping: 18, stiffness: 360 }}
            className="flex-shrink-0 inline-flex items-center gap-1 rounded-full border border-amber-300/80 dark:border-dream-neon-yellow/50 bg-pastel-yellow/90 dark:bg-dream-neon-yellow/20 px-2 py-0.5 text-[10px] font-black text-amber-800 dark:text-dream-neon-yellow shadow-sm"
          >
            <Sparkles size={10} className="flex-shrink-0" />
            <span>{updateBadgeLabel}</span>
          </motion.span>
        )}
      </AnimatePresence>
    </Link>
  )
}

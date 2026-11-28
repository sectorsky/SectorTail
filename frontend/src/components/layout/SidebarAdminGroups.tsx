'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible administrative navigation groups with localStorage persistence and active-route expansion.
 * JA: localStorage による開閉状態保持と現在ルート自動展開を備えた折りたたみ式管理者メニュー群。
 */
import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronDown } from 'lucide-react'
import {
  AdminNavGroup,
  AdminNavGroupKey,
  isNavItemActive,
} from '@/components/layout/sidebarNavConfig'
import { SidebarNavLink } from '@/components/layout/SidebarNavLink'

const STORAGE_KEY = 'sectortail_admin_nav_groups'

const DEFAULT_EXPANDED: Record<AdminNavGroupKey, boolean> = {
  operations: true,
  access: true,
  audit: true,
}

interface SidebarAdminGroupsProps {
  groups: AdminNavGroup[]
  pathname: string
  allHrefs: string[]
  onClose?: () => void
  hasSystemUpdate: boolean
  updateBadgeLabel: string
  sectionTitle: string
  t: (key: string) => string
}

/**
 * EN: Renders 3 grouped collapsible admin sections inside the sidebar.
 * JA: サイドバー内に 3 グループ構成の折りたたみ可能な管理者セクションを描画。
 */
export default function SidebarAdminGroups({
  groups,
  pathname,
  allHrefs,
  onClose,
  hasSystemUpdate,
  updateBadgeLabel,
  sectionTitle,
  t,
}: SidebarAdminGroupsProps) {
  const [expanded, setExpanded] = useState<Record<AdminNavGroupKey, boolean>>(DEFAULT_EXPANDED)

  useEffect(() => {
    // EN: Hydrate persisted group toggles and ensure the active route's group starts open.
    // JA: 保存済み開閉状態を復元し、現在表示中ページのグループを自動展開。
    const timer = window.setTimeout(() => {
      let next: Record<AdminNavGroupKey, boolean> = { ...DEFAULT_EXPANDED }
      try {
        const raw = localStorage.getItem(STORAGE_KEY)
        if (raw) {
          const parsed = JSON.parse(raw) as Partial<Record<AdminNavGroupKey, boolean>>
          next = {
            operations: typeof parsed.operations === 'boolean' ? parsed.operations : true,
            access: typeof parsed.access === 'boolean' ? parsed.access : true,
            audit: typeof parsed.audit === 'boolean' ? parsed.audit : true,
          }
        }
      } catch {
        next = { ...DEFAULT_EXPANDED }
      }

      const activeGroup = groups.find(group =>
        group.items.some(item => isNavItemActive(item.href, allHrefs, pathname))
      )
      if (activeGroup) {
        next[activeGroup.key] = true
      }
      setExpanded(next)
    }, 0)

    return () => window.clearTimeout(timer)
  }, [pathname, groups, allHrefs])

  const toggleGroup = (key: AdminNavGroupKey) => {
    setExpanded(prev => {
      const next = { ...prev, [key]: !prev[key] }
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      } catch {
        // EN: Ignore storage quota or private-browsing errors cleanly.
        // JA: ストレージ容量上限やプライベートブラウズ例外を無視して継続。
      }
      return next
    })
  }

  return (
    <div className="pt-4 space-y-2">
      <div className="px-4 pb-1">
        <p className="text-xs font-black text-gray-400 dark:text-gray-500 uppercase tracking-wider">
          {sectionTitle}
        </p>
      </div>

      {groups.map(group => {
        const isOpen = expanded[group.key]
        const containsActive = group.items.some(item => isNavItemActive(item.href, allHrefs, pathname))

        return (
          <div key={group.key} className="space-y-1">
            <button
              type="button"
              onClick={() => toggleGroup(group.key)}
              aria-expanded={isOpen}
              className={`w-full flex items-center justify-between px-3 py-1.5 rounded-xl text-[11px] font-black tracking-wide transition-colors ${
                containsActive
                  ? 'text-blue-600 dark:text-dream-neon-blue bg-pastel-blue/15 dark:bg-dream-surface/70'
                  : 'text-gray-400 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50'
              }`}
            >
              <span className="truncate">{t(group.labelKey)}</span>
              <ChevronDown
                size={14}
                className={`flex-shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-0' : '-rotate-90'}`}
              />
            </button>

            <AnimatePresence initial={false}>
              {isOpen && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  transition={{ duration: 0.18 }}
                  className="overflow-hidden space-y-1"
                >
                  {group.items.map(item => (
                    <SidebarNavLink
                      key={item.href}
                      item={item}
                      pathname={pathname}
                      allHrefs={allHrefs}
                      onClick={onClose}
                      label={t(item.labelKey)}
                      taskCount={0}
                      hasUpdate={hasSystemUpdate}
                      updateBadgeLabel={updateBadgeLabel}
                    />
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )
      })}
    </div>
  )
}

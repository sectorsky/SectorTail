'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Keyboard-driven Cmd+K / Ctrl+K command palette for jumping across application pages and server routes.
 * JA: アプリ内の各ページおよびサーバー個別画面へ即座に移動できる Cmd+K / Ctrl+K コマンドパレット。
 */
import { useEffect, useMemo, useRef, useState, type ComponentType, type KeyboardEvent } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { Search, X, CornerDownLeft } from 'lucide-react'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import {
  ADMIN_NAV_GROUPS,
  NAV_ITEMS,
  SERVER_SUBROUTES,
  canViewNavItem,
  resolveServerSubrouteHref,
} from '@/components/layout/sidebarNavConfig'

interface CommandEntry {
  id: string
  label: string
  subtitle: string
  href: string
  category: 'page' | 'admin' | 'server'
  icon: ComponentType<{ size?: number; className?: string }>
  keywords: string
}

interface ServerSummary {
  id: string
  name: string
  status?: string
}

interface CommandPaletteModalProps {
  open: boolean
  onClose: () => void
}

/**
 * EN: Global quick-jump palette filtering pages and per-server destinations.
 * JA: 権限に応じてページとサーバー個別ルートを絞り込みジャンプできるグローバルパレット。
 */
export default function CommandPaletteModal({ open, onClose }: CommandPaletteModalProps) {
  const router = useRouter()
  const pathname = usePathname()
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [servers, setServers] = useState<ServerSummary[]>([])
  const inputRef = useRef<HTMLInputElement>(null)

  const isAdmin = user?.role === 'admin'
  const canSeeServers = isAdmin || hasPermission('menu.servers.read')

  useEffect(() => {
    if (!open) return
    const focusTimer = window.setTimeout(() => {
      setQuery('')
      setSelectedIndex(0)
      inputRef.current?.focus()
    }, 30)

    let cancelled = false
    if (canSeeServers) {
      serverApi
        .list()
        .then(res => {
          if (cancelled) return
          const rows = Array.isArray(res.data) ? res.data : (res.data?.items ?? [])
          setServers(rows.map((s: ServerSummary) => ({ id: s.id, name: s.name, status: s.status })))
        })
        .catch(() => {
          if (!cancelled) setServers([])
        })
    }

    return () => {
      cancelled = true
      window.clearTimeout(focusTimer)
    }
  }, [open, canSeeServers])

  const allEntries = useMemo<CommandEntry[]>(() => {
    const entries: CommandEntry[] = []

    NAV_ITEMS.filter(item => canViewNavItem(item, isAdmin, hasPermission)).forEach(item => {
      const label = t(item.labelKey)
      entries.push({
        id: `page:${item.href}`,
        label,
        subtitle: item.href,
        href: item.href,
        category: 'page',
        icon: item.icon,
        keywords: `${label} ${item.href}`.toLowerCase(),
      })
    })

    ADMIN_NAV_GROUPS.forEach(group => {
      const groupLabel = t(group.labelKey)
      group.items
        .filter(item => canViewNavItem(item, isAdmin, hasPermission))
        .forEach(item => {
          const label = t(item.labelKey)
          entries.push({
            id: `admin:${item.href}`,
            label,
            subtitle: `${t('nav.admin_section')} / ${groupLabel}`,
            href: item.href,
            category: 'admin',
            icon: item.icon,
            keywords: `${label} ${groupLabel} ${item.href} admin`.toLowerCase(),
          })
        })
    })

    const hasSearchText = query.trim().length > 0
    servers.forEach(srv => {
      SERVER_SUBROUTES.forEach((sub, idx) => {
        // EN: When query is empty, show only primary server overview rows to keep list scannable.
        // JA: 未入力時は各サーバーの概要ルートのみ表示し、検索入力時に配下ルートを展開。
        if (!hasSearchText && idx > 0) return
        if (sub.requiredPermission && !isAdmin && !hasPermission(sub.requiredPermission)) return
        const routeLabel = t(sub.labelKey)
        const targetHref = resolveServerSubrouteHref(sub, srv.id)
        entries.push({
          id: `server:${srv.id}:${sub.suffix || 'overview'}`,
          label: idx === 0 ? srv.name : `${srv.name} — ${routeLabel}`,
          subtitle: targetHref,
          href: targetHref,
          category: 'server',
          icon: sub.icon,
          keywords: `${srv.name} ${routeLabel} server ${sub.suffix} ${targetHref}`.toLowerCase(),
        })
      })
    })

    return entries
  }, [isAdmin, hasPermission, servers, t, query])

  const filteredEntries = useMemo(() => {
    const tokens = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
    if (tokens.length === 0) return allEntries.slice(0, 20)
    return allEntries.filter(entry => tokens.every(tok => entry.keywords.includes(tok))).slice(0, 30)
  }, [allEntries, query])

  const activeIndex = filteredEntries.length === 0 ? 0 : Math.min(selectedIndex, filteredEntries.length - 1)

  const navigateTo = (href: string) => {
    onClose()
    if (href !== pathname) {
      window.dispatchEvent(new CustomEvent('navigation-start'))
      router.push(href)
    }
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault()
      onClose()
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      setSelectedIndex(prev => (filteredEntries.length === 0 ? 0 : (prev + 1) % filteredEntries.length))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setSelectedIndex(prev =>
        filteredEntries.length === 0 ? 0 : (prev - 1 + filteredEntries.length) % filteredEntries.length
      )
    } else if (e.key === 'Enter' && filteredEntries[activeIndex]) {
      e.preventDefault()
      navigateTo(filteredEntries[activeIndex].href)
    }
  }

  const categoryLabel = (category: CommandEntry['category']) => {
    if (category === 'admin') return t('command_palette.category_admin')
    if (category === 'server') return t('command_palette.category_server')
    return t('command_palette.category_page')
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          onClick={onClose}
          className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4 bg-black/40 backdrop-blur-sm"
        >
          <motion.div
            initial={{ scale: 0.92, y: 16, opacity: 0 }}
            animate={{ scale: 1, y: 0, opacity: 1 }}
            exit={{ scale: 0.92, y: 16, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            onClick={e => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-label={t('command_palette.title')}
            className="card-puffy w-full max-w-xl p-0 overflow-hidden shadow-2xl"
          >
            <div className="flex items-center gap-3 px-4 py-3.5 border-b border-pastel-blue/20 dark:border-dream-border">
              <Search size={18} className="text-pastel-pink flex-shrink-0" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={e => {
                  setQuery(e.target.value)
                  setSelectedIndex(0)
                }}
                onKeyDown={handleKeyDown}
                placeholder={t('command_palette.placeholder')}
                className="flex-1 bg-transparent text-sm font-bold text-gray-800 dark:text-white placeholder:text-gray-400 focus:outline-none"
              />
              <button
                type="button"
                onClick={onClose}
                aria-label={t('common.close')}
                className="p-1.5 rounded-xl text-gray-400 hover:text-gray-700 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
              >
                <X size={16} />
              </button>
            </div>

            <div className="max-h-[55vh] overflow-y-auto p-2 space-y-1">
              {filteredEntries.length === 0 ? (
                <p className="py-8 text-center text-xs font-bold text-gray-400 dark:text-gray-500">
                  {t('command_palette.empty')}
                </p>
              ) : (
                filteredEntries.map((entry, idx) => {
                  const isSelected = idx === activeIndex
                  return (
                    <button
                      key={entry.id}
                      type="button"
                      onMouseEnter={() => setSelectedIndex(idx)}
                      onClick={() => navigateTo(entry.href)}
                      className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-2xl text-left transition-all ${
                        isSelected
                          ? 'bg-gradient-to-r from-pastel-blue/40 to-pastel-pink/40 dark:from-dream-neon-blue/20 dark:to-dream-neon-pink/20 text-gray-900 dark:text-white shadow-sm'
                          : 'text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/15 dark:hover:bg-dream-surface/70'
                      }`}
                    >
                      <entry.icon size={17} className="flex-shrink-0 text-blue-500 dark:text-dream-neon-blue" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-extrabold truncate">{entry.label}</p>
                        <p className="text-[11px] font-semibold text-gray-400 dark:text-gray-400 truncate">
                          {entry.subtitle}
                        </p>
                      </div>
                      <span className="flex-shrink-0 px-2 py-0.5 rounded-full text-[10px] font-black bg-pastel-blue/20 dark:bg-dream-surface text-gray-600 dark:text-gray-300">
                        {categoryLabel(entry.category)}
                      </span>
                      {isSelected && <CornerDownLeft size={14} className="flex-shrink-0 text-gray-500 dark:text-gray-300" />}
                    </button>
                  )
                })
              )}
            </div>

            <div className="px-4 py-2 border-t border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface/50 flex items-center justify-between text-[11px] font-bold text-gray-400 dark:text-gray-400">
              <span>{t('command_palette.hint_arrows')}</span>
              <span>ESC</span>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

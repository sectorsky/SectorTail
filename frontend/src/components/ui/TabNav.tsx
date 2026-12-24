'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Link-based tab row for moving between sibling pages. It scrolls sideways on narrow screens and keeps the
 *     current tab in view.
 * JA: 同じ階層の画面を行き来するリンク式のタブ。狭い画面では横にスクロールし、現在のタブを見える位置に保つ。
 */
import { useEffect, useRef, type ComponentType } from 'react'
import Link from 'next/link'
import { cn } from '@/lib/utils'

export interface TabNavItem {
  key: string
  href: string
  label: string
  icon?: ComponentType<{ size?: number; className?: string }>
  badge?: number
}

interface TabNavProps {
  items: TabNavItem[]
  active: string
  label: string
  className?: string
}

export default function TabNav({ items, active, label, className }: TabNavProps) {
  const listRef = useRef<HTMLElement>(null)

  useEffect(() => {
    const list = listRef.current
    const current = list?.querySelector<HTMLElement>('[aria-current="page"]')
    if (!list || !current) return
    list.scrollLeft = current.offsetLeft - (list.clientWidth - current.offsetWidth) / 2
  }, [active, items.length])

  return (
    <nav ref={listRef} aria-label={label} className={cn('relative flex gap-1 overflow-x-auto overscroll-x-contain [scrollbar-width:none]', className)}>
      {items.map((item) => {
        const Icon = item.icon
        const current = item.key === active
        return (
          <Link
            key={item.key}
            href={item.href}
            aria-current={current ? 'page' : undefined}
            className={cn(
              'flex min-h-11 shrink-0 items-center gap-2 whitespace-nowrap rounded-2xl px-3.5 text-sm font-bold transition-colors',
              current
                ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink'
                : 'text-gray-600 hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/40',
            )}
          >
            {Icon && <Icon size={16} className="shrink-0" />}
            <span>{item.label}</span>
            {item.badge ? (
              <span className="rounded-full bg-pastel-pink px-1.5 text-xs font-black text-ink">{item.badge > 99 ? '99+' : item.badge}</span>
            ) : null}
          </Link>
        )
      })}
    </nav>
  )
}

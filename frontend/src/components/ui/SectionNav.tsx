'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Navigation for areas with many sections. It shows a tab row while every tab fits, and otherwise a button that
 *     names the current section and opens the whole list, so no section is ever hidden behind sideways scrolling.
 * JA: 区分が多い画面のナビゲーション。すべて収まる幅ではタブを並べ、収まらない幅では現在の区分名を示すボタンにして、
 *     押すと一覧を開く。横スクロールの先に区分が隠れることをなくす。
 */
import { useEffect, useId, useRef, useState } from 'react'
import Link from 'next/link'
import { ChevronDown, LayoutGrid } from 'lucide-react'
import TabNav, { TabMark, type TabNavItem } from '@/components/ui/TabNav'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

/**
 * EN: Width of the containing area from which the tab row fits.
 * JA: タブの列が収まるようになる、置き場所の幅。
 */
const FIT_CLASSES = {
  small: { row: 'hidden @min-[38rem]:block', picker: '@min-[38rem]:hidden', icon: 'hidden' },
  medium: { row: 'hidden @min-[46rem]:block', picker: '@min-[46rem]:hidden', icon: 'hidden @min-[46rem]:block' },
  wide: { row: 'hidden @min-[54rem]:block', picker: '@min-[54rem]:hidden', icon: 'hidden @min-[66rem]:block' },
} as const

interface SectionNavProps {
  items: TabNavItem[]
  active: string
  label: string
  fit: keyof typeof FIT_CLASSES
  onSelect?: (key: string) => void
  className?: string
}

export default function SectionNav({ items, active, label, fit, onSelect, className }: SectionNavProps) {
  const { t } = useI18n()
  const panelId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const [open, setOpen] = useState(false)
  const current = items.find((item) => item.key === active) ?? items[0]
  const otherMark = items.find((item) => item.mark && item.key !== current?.key)?.mark

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  if (!current) return null
  const CurrentIcon = current.icon

  const entryClass = (selected: boolean) =>
    cn(
      'flex min-h-14 w-full items-center gap-2 rounded-2xl px-2.5 py-2 text-left text-xs font-bold leading-tight transition-colors min-[380px]:text-sm sm:px-3',
      selected
        ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink'
        : 'bg-pastel-blue/15 text-gray-700 hover:bg-pastel-blue/30 dark:bg-dream-bg/60 dark:text-gray-100 dark:hover:bg-dream-border/60',
    )

  return (
    <div ref={rootRef} className={cn('@container relative', className)}>
      <div className={FIT_CLASSES[fit].row}>
        <TabNav items={items} active={active} label={label} onSelect={onSelect} iconClassName={FIT_CLASSES[fit].icon} />
      </div>
      <div className={FIT_CLASSES[fit].picker}>
        <button
          ref={triggerRef}
          type="button"
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
          aria-label={t('ui.section_switch', { name: current.label })}
          onClick={() => setOpen((value) => !value)}
          className="flex min-h-11 w-full items-center gap-2.5 rounded-2xl border-2 border-pastel-blue/60 bg-white px-3 text-left text-base font-extrabold text-gray-800 dark:border-dream-border dark:bg-dream-bg/60 dark:text-white"
        >
          {CurrentIcon && <CurrentIcon size={18} className="shrink-0" />}
          <span className="min-w-0 flex-1 truncate">
            {current.label}
            {current.count !== undefined && <span className="ml-2 text-sm font-bold tabular-nums text-gray-600 dark:text-gray-300">{current.count}</span>}
          </span>
          {current.mark && <TabMark text={current.mark} />}
          {!current.mark && otherMark && <TabMark text={otherMark} />}
          <span className="inline-flex shrink-0 items-center gap-1.5 text-sm font-bold text-blue-600 dark:text-dream-neon-blue">
            <LayoutGrid size={16} aria-hidden="true" />
            {t('ui.section_list')}
            <ChevronDown size={18} aria-hidden="true" className={cn('transition-transform', open && 'rotate-180')} />
          </span>
        </button>
        {open && (
          <nav
            id={panelId}
            aria-label={label}
            className="card-puffy absolute inset-x-0 top-full z-20 mt-2 max-h-[70dvh] overflow-y-auto rounded-3xl p-2.5"
          >
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {items.map((item) => {
                const Icon = item.icon
                const selected = item.key === active
                const body = (
                  <>
                    {Icon && <Icon size={18} className="shrink-0" />}
                    <span className="min-w-0 flex-1 break-words">{item.label}</span>
                    {item.count !== undefined && <span className="shrink-0 text-xs font-bold tabular-nums opacity-80">{item.count}</span>}
                    {item.mark && <TabMark text={item.mark} />}
                  </>
                )
                return (
                  <li key={item.key}>
                    {item.href ? (
                      <Link href={item.href} aria-current={selected ? 'page' : undefined} onClick={() => setOpen(false)} className={entryClass(selected)}>
                        {body}
                      </Link>
                    ) : (
                      <button
                        type="button"
                        aria-current={selected ? 'true' : undefined}
                        onClick={() => {
                          setOpen(false)
                          triggerRef.current?.focus()
                          onSelect?.(item.key)
                        }}
                        className={entryClass(selected)}
                      >
                        {body}
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          </nav>
        )}
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Navigation for areas with many sections. Every section is in view at any width: one row where there is room, and
 *     otherwise a grid of two rows. A list behind a button, or sideways scrolling, would leave people guessing what is there.
 * JA: 区分が多い画面のナビゲーション。どの幅でもすべての区分を見せる。幅があれば 1 列に、なければ 2 段に並べる。
 *     ボタンの中の一覧や横スクロールにすると、何があるのかが見ただけでは分からなくなる。
 */
import Link from 'next/link'
import { TabMark, type TabNavItem } from '@/components/ui/TabNav'
import { cn } from '@/lib/utils'

export interface SectionNavItem extends TabNavItem {
  /** EN: Label with line breaks for narrow tiles. JA: 幅の狭いタイルで使う、改行を入れた名前。 */
  compactLabel?: string
}

/**
 * EN: Classes that apply from the container width at which one row fits. Tiles put the icon above the name.
 * JA: 1 列に収まる幅から適用するクラス。タイルは、名前の上にアイコンを置く。
 */
const FIT_CLASSES = {
  small: {
    row: '@min-[38rem]:flex-nowrap @min-[38rem]:bg-transparent @min-[38rem]:p-0 @min-[38rem]:dark:bg-transparent',
    tab: 'min-h-11 @min-[38rem]:grow-0 @min-[38rem]:basis-auto @min-[38rem]:whitespace-nowrap @min-[38rem]:gap-2 @min-[38rem]:px-3 @min-[38rem]:text-sm',
    icon: 'hidden @min-[38rem]:block',
    compact: '@min-[38rem]:hidden',
    full: '@min-[38rem]:not-sr-only',
  },
  medium: {
    row: '@min-[46rem]:flex-nowrap @min-[46rem]:bg-transparent @min-[46rem]:p-0 @min-[46rem]:dark:bg-transparent',
    tab: 'min-h-11 @min-[46rem]:grow-0 @min-[46rem]:basis-auto @min-[46rem]:whitespace-nowrap @min-[46rem]:gap-2 @min-[46rem]:px-3 @min-[46rem]:text-sm',
    icon: 'hidden @min-[46rem]:block',
    compact: '@min-[46rem]:hidden',
    full: '@min-[46rem]:not-sr-only',
  },
  tiles: {
    row: '@min-[36rem]:flex-nowrap @min-[54rem]:bg-transparent @min-[54rem]:p-0 @min-[54rem]:dark:bg-transparent',
    tab: 'min-h-14 flex-col @min-[36rem]:basis-0 @min-[54rem]:min-h-11 @min-[54rem]:grow-0 @min-[54rem]:basis-auto @min-[54rem]:flex-row @min-[54rem]:gap-2 @min-[54rem]:whitespace-nowrap @min-[54rem]:px-3 @min-[54rem]:text-sm',
    icon: '@min-[54rem]:hidden @min-[66rem]:block',
    compact: '@min-[54rem]:hidden',
    full: '@min-[54rem]:not-sr-only',
  },
} as const

interface SectionNavProps {
  items: SectionNavItem[]
  active: string
  label: string
  fit: keyof typeof FIT_CLASSES
  onSelect?: (key: string) => void
  className?: string
}

export default function SectionNav({ items, active, label, fit, onSelect, className }: SectionNavProps) {
  const asLinks = items.every((item) => item.href)
  const Row = asLinks ? 'nav' : 'div'
  const style = FIT_CLASSES[fit]
  // EN: Five or six sections make two even rows of three; four share one row, and eight make two rows of four.
  // JA: 5〜6 個は 3 個ずつの 2 段、4 個までは 1 段、7〜8 個は 4 個ずつの 2 段にそろえる。
  const basis = items.length === 5 || items.length === 6 ? 'basis-[30%]' : 'basis-[22%]'

  return (
    <div className={cn('@container', className)}>
      <Row
        role={asLinks ? undefined : 'tablist'}
        aria-label={label}
        className={cn('flex flex-wrap gap-1 rounded-3xl bg-pastel-blue/20 p-1 dark:bg-dream-bg/60', style.row)}
      >
        {items.map((item) => {
          const Icon = item.icon
          const selected = item.key === active
          const classes = cn(
            'relative flex grow items-center justify-center gap-1 rounded-2xl px-0 py-1 text-center text-xs font-bold leading-tight transition-colors',
            basis,
            style.tab,
            selected
              ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink'
              : 'text-gray-700 hover:bg-pastel-blue/30 dark:text-gray-100 dark:hover:bg-dream-border/50',
          )
          const body = (
            <>
              {Icon && <Icon size={18} className={cn('shrink-0', style.icon)} />}
              {item.compactLabel && <span aria-hidden="true" className={cn('whitespace-pre-line', style.compact)}>{item.compactLabel}</span>}
              <span className={cn(item.compactLabel && 'sr-only', item.compactLabel && style.full)}>{item.label}</span>
              {item.count !== undefined && <span className="text-xs font-bold tabular-nums opacity-80">{item.count}</span>}
              {item.mark && <TabMark text={item.mark} />}
            </>
          )
          return item.href ? (
            <Link key={item.key} href={item.href} aria-current={selected ? 'page' : undefined} className={classes}>
              {body}
            </Link>
          ) : (
            <button key={item.key} type="button" role="tab" aria-selected={selected} onClick={() => onSelect?.(item.key)} className={classes}>
              {body}
            </button>
          )
        })}
      </Row>
    </div>
  )
}

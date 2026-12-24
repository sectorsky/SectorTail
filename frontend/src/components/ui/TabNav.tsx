'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tab row for switching between sibling pages (links) or sections of one page (buttons). Every tab is visible at
 *     once: narrow screens share the width equally and drop the icons. Use SectionNav when there are more than four.
 * JA: 同じ階層の画面（リンク）や、1 画面の中の区分（ボタン）を切り替えるタブ。すべてのタブを一度に見せるため、
 *     狭い画面では幅を等分してアイコンを省く。5 つ以上ある場合は SectionNav を使う。
 */
import type { ComponentType } from 'react'
import Link from 'next/link'
import { cn } from '@/lib/utils'

export interface TabNavItem {
  key: string
  label: string
  icon?: ComponentType<{ size?: number; className?: string }>
  href?: string
  count?: number
  /** EN: Description of the dot shown on the tab, such as "unsaved changes". JA: タブに付ける点の説明（「未保存の変更」など）。 */
  mark?: string
}

interface TabNavProps {
  items: TabNavItem[]
  active: string
  label: string
  /** EN: Handles tabs without href. JA: href のないタブを選んだときの処理。 */
  onSelect?: (key: string) => void
  /** EN: Decides at which width icons appear. JA: アイコンを表示する幅を決めるクラス。 */
  iconClassName?: string
}

export function TabMark({ text }: { text: string }) {
  return (
    <span className="inline-flex shrink-0 items-center" title={text}>
      <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full bg-rose-500 ring-2 ring-white dark:bg-dream-neon-pink dark:ring-dream-surface" />
      <span className="sr-only">{text}</span>
    </span>
  )
}

export default function TabNav({ items, active, label, onSelect, iconClassName = 'hidden sm:block' }: TabNavProps) {
  const asLinks = items.every((item) => item.href)
  const Wrapper = asLinks ? 'nav' : 'div'
  return (
    <Wrapper role={asLinks ? undefined : 'tablist'} aria-label={label} className="surface-groove grid auto-cols-fr grid-flow-col gap-1 rounded-3xl p-1 sm:flex sm:w-fit">
      {items.map((item) => {
        const Icon = item.icon
        const current = item.key === active
        const classes = cn(
          'flex min-h-11 items-center justify-center gap-2 rounded-[1.25rem] px-1.5 py-1 text-center text-xs font-bold leading-tight transition-colors sm:whitespace-nowrap sm:px-3 sm:text-sm',
          current
            ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-ink'
            : 'text-gray-700 hover:bg-selected/60 dark:text-gray-200',
        )
        const body = (
          <>
            {Icon && <Icon size={16} className={cn('shrink-0', iconClassName)} />}
            <span>{item.label}</span>
            {item.count !== undefined && <span className="text-xs font-bold tabular-nums opacity-80">{item.count}</span>}
            {item.mark && <TabMark text={item.mark} />}
          </>
        )
        return item.href ? (
          <Link key={item.key} href={item.href} aria-current={current ? 'page' : undefined} className={classes}>
            {body}
          </Link>
        ) : (
          <button key={item.key} type="button" role="tab" aria-selected={current} onClick={() => onSelect?.(item.key)} className={classes}>
            {body}
          </button>
        )
      })}
    </Wrapper>
  )
}

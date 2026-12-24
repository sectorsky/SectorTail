'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Switch between a few views of the same page. The tinted track and white selected part look different from
 *     action buttons, so "what am I looking at" is not confused with "what can I do".
 * JA: 同じ画面の表示を切り替える部品。色付きの溝と白い選択部分で操作ボタンと見分けが付くようにし、
 *     「今どれを見ているか」と「何ができるか」が混ざらないようにする。
 */
import type { ComponentType } from 'react'
import Link from 'next/link'
import { cn } from '@/lib/utils'

export interface SegmentedOption<K extends string> {
  key: K
  label: string
  icon?: ComponentType<{ size?: number; className?: string }>
  count?: number
  /** EN: Opens another page instead of switching in place. JA: その場での切り替えではなく、別の画面を開く。 */
  href?: string
}

interface SegmentedTabsProps<K extends string> {
  options: SegmentedOption<K>[]
  value: K | ''
  onChange?: (key: K) => void
  label: string
  /** EN: "small" suits filters above a list. JA: 一覧の上に置く絞り込みには "small" を使う。 */
  size?: 'normal' | 'small'
  className?: string
}

export default function SegmentedTabs<K extends string>({ options, value, onChange, label, size = 'normal', className }: SegmentedTabsProps<K>) {
  const small = size === 'small'
  const asLinks = options.every((option) => option.href)
  const Wrapper = asLinks ? 'nav' : 'div'
  return (
    <Wrapper
      role={asLinks ? undefined : 'tablist'}
      aria-label={label}
      className={cn('grid auto-cols-fr grid-flow-col gap-1 rounded-2xl bg-pastel-blue/30 p-1 dark:bg-dream-bg/70 sm:inline-grid', className)}
    >
      {options.map((option) => {
        const Icon = option.icon
        const selected = option.key === value
        const classes = cn(
          'flex items-center justify-center gap-2 rounded-xl py-1 text-center font-extrabold leading-tight transition-colors',
          small ? 'min-h-9 px-2 text-xs sm:px-3.5' : 'min-h-11 px-3 text-sm sm:px-6 sm:text-base',
          selected
            ? 'bg-white text-blue-700 shadow-sm dark:bg-dream-surface dark:text-dream-neon-blue'
            : 'text-gray-600 hover:bg-white/50 dark:text-gray-300 dark:hover:bg-dream-surface/50',
        )
        const body = (
          <>
            {Icon && <Icon size={small ? 14 : 18} className="hidden shrink-0 sm:block" />}
            <span>{option.label}</span>
            {option.count !== undefined && <span className="text-xs font-bold tabular-nums opacity-80">{option.count}</span>}
          </>
        )
        return option.href ? (
          <Link key={option.key} href={option.href} aria-current={selected ? 'page' : undefined} className={classes}>{body}</Link>
        ) : (
          <button key={option.key} type="button" role="tab" aria-selected={selected} onClick={() => onChange?.(option.key)} className={classes}>{body}</button>
        )
      })}
    </Wrapper>
  )
}

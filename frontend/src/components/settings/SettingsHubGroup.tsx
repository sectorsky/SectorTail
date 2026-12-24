'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One group of the settings hub. Each group has its own colour and icon, so a place in the list can be recognised
 *     before its text is read.
 * JA: 設定の入口に並べる 1 グループ。グループごとに色とアイコンを変え、文字を読む前に場所の見当が付くようにする。
 */
import type { ReactNode } from 'react'
import Link from 'next/link'
import { ChevronRight } from 'lucide-react'
import type { NavIcon, SettingsGroupTone } from '@/components/layout/navConfig'
import { cn } from '@/lib/utils'

export interface SettingsHubItem {
  key: string
  label: string
  description: string
  icon: NavIcon
  href?: string
  onSelect?: () => void
  badge?: string
}

const TONES: Record<SettingsGroupTone, { panel: string; badge: string; icon: string }> = {
  pink: {
    panel: 'border-pastel-pink from-pastel-pink/45 to-pastel-pink/15 dark:border-dream-neon-pink/40 dark:from-dream-neon-pink/20 dark:to-dream-neon-pink/5',
    badge: 'bg-pastel-pink dark:bg-dream-neon-pink',
    icon: 'bg-pastel-pink/40 text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink',
  },
  blue: {
    panel: 'border-pastel-blue from-pastel-blue/50 to-pastel-blue/20 dark:border-dream-neon-blue/40 dark:from-dream-neon-blue/20 dark:to-dream-neon-blue/5',
    badge: 'bg-pastel-blue dark:bg-dream-neon-blue',
    icon: 'bg-pastel-blue/40 text-blue-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue',
  },
  purple: {
    panel: 'border-pastel-purple from-pastel-purple/45 to-pastel-purple/15 dark:border-dream-neon-purple/40 dark:from-dream-neon-purple/20 dark:to-dream-neon-purple/5',
    badge: 'bg-pastel-purple dark:bg-dream-neon-purple',
    icon: 'bg-pastel-purple/35 text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple',
  },
  green: {
    panel: 'border-pastel-green from-pastel-green/50 to-pastel-green/20 dark:border-dream-neon-green/40 dark:from-dream-neon-green/20 dark:to-dream-neon-green/5',
    badge: 'bg-pastel-green dark:bg-dream-neon-green',
    icon: 'bg-pastel-green/45 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green',
  },
  yellow: {
    panel: 'border-amber-200 from-pastel-yellow/65 to-pastel-yellow/25 dark:border-dream-neon-yellow/40 dark:from-dream-neon-yellow/20 dark:to-dream-neon-yellow/5',
    badge: 'bg-pastel-yellow dark:bg-dream-neon-yellow',
    icon: 'bg-pastel-yellow text-amber-700 dark:bg-dream-neon-yellow/20 dark:text-dream-neon-yellow',
  },
  gray: {
    panel: 'border-gray-200 from-gray-100 to-white dark:border-dream-border dark:from-dream-border/50 dark:to-dream-border/20',
    badge: 'bg-gray-200 dark:bg-gray-300',
    icon: 'bg-gray-100 text-gray-600 dark:bg-dream-border/60 dark:text-gray-200',
  },
}

const ENTRY =
  'flex w-full items-center gap-3 rounded-2xl bg-white/90 p-3 text-left shadow-sm transition hover:bg-white hover:shadow-md dark:bg-dream-surface dark:hover:bg-dream-surface'

function Entry({ item, iconClass }: { item: SettingsHubItem; iconClass: string }) {
  const Icon = item.icon
  const body = (
    <>
      <span aria-hidden="true" className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-xl', iconClass)}>
        <Icon size={20} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-2 text-base font-extrabold leading-snug text-gray-800 dark:text-white">
          {item.label}
          {item.badge && <span className="rounded-full bg-pastel-pink px-2 text-xs font-extrabold leading-5 text-ink">{item.badge}</span>}
        </span>
        <span className="mt-0.5 block text-sm leading-snug text-gray-600 dark:text-gray-300">{item.description}</span>
      </span>
      <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-400" />
    </>
  )
  return item.href ? (
    <Link href={item.href} className={ENTRY}>
      {body}
    </Link>
  ) : (
    <button type="button" onClick={item.onSelect} className={ENTRY}>
      {body}
    </button>
  )
}

interface SettingsHubGroupProps {
  id: string
  label: string
  icon: NavIcon
  tone: SettingsGroupTone
  items: SettingsHubItem[]
  /** EN: Setting changed in place, below the entries. JA: 一覧の下に置く、その場で変えられる設定。 */
  children?: ReactNode
}

export default function SettingsHubGroup({ id, label, icon: GroupIcon, tone, items, children }: SettingsHubGroupProps) {
  const colors = TONES[tone]
  return (
    <section aria-labelledby={`settings-${id}`} className={cn('mb-5 break-inside-avoid rounded-3xl border-2 bg-gradient-to-b p-3 sm:p-4', colors.panel)}>
      <h2 id={`settings-${id}`} className="mb-3 flex items-center gap-2.5 px-1 text-lg font-extrabold text-gray-800 dark:text-white">
        <span aria-hidden="true" className={cn('flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink', colors.badge)}>
          <GroupIcon size={19} />
        </span>
        {label}
      </h2>
      <ul className="space-y-2">
        {items.map((item) => (
          <li key={item.key}>
            <Entry item={item} iconClass={colors.icon} />
          </li>
        ))}
      </ul>
      {children && <div className="mt-2 rounded-2xl bg-white/90 p-3 shadow-sm dark:bg-dream-surface">{children}</div>}
    </section>
  )
}

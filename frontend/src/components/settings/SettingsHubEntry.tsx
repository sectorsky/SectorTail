'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One entry of the settings hub: what it is called and what can be done there.
 * JA: 設定の入口に並べる 1 項目。名前と、そこで何ができるかを表示する。
 */
import Link from 'next/link'
import { ChevronRight } from 'lucide-react'
import type { NavIcon } from '@/components/layout/navConfig'

export interface SettingsHubItem {
  key: string
  label: string
  description: string
  icon: NavIcon
  href?: string
  onSelect?: () => void
  badge?: string
}

const CLASS_NAME =
  'card-puffy flex h-full w-full items-center gap-3.5 p-4 text-left transition-transform hover:-translate-y-0.5'

export default function SettingsHubEntry({ item }: { item: SettingsHubItem }) {
  const Icon = item.icon
  const body = (
    <>
      <span aria-hidden="true" className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg/60 dark:text-dream-neon-blue">
        <Icon size={21} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
          {item.label}
          {item.badge && <span className="rounded-full bg-pastel-pink px-2 text-xs font-black leading-5 text-ink">{item.badge}</span>}
        </span>
        <span className="mt-0.5 block text-sm text-gray-600 dark:text-gray-300">{item.description}</span>
      </span>
      <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-400" />
    </>
  )
  return item.href ? (
    <Link href={item.href} className={CLASS_NAME}>
      {body}
    </Link>
  ) : (
    <button type="button" onClick={item.onSelect} className={CLASS_NAME}>
      {body}
    </button>
  )
}

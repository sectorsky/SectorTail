'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One player in any of the player lists: who it is, one main action, and the rest behind a menu.
 * JA: どの一覧でも共通で使う、プレイヤー 1 人分の行。名前、主な操作 1 つ、そのほかの操作はメニューに置く。
 */
import type { ReactNode } from 'react'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { cn } from '@/lib/utils'

interface PlayerRowProps {
  name: string
  online?: boolean
  badges?: ReactNode
  detail?: ReactNode
  action?: ReactNode
  menu?: ActionMenuItem[]
}

export function PlayerBadge({ children }: { children: ReactNode }) {
  return <span className="rounded-full bg-pastel-purple/30 px-2.5 text-xs font-bold leading-6 text-purple-800 dark:bg-dream-neon-purple/20 dark:text-purple-200">{children}</span>
}

export default function PlayerRow({ name, online = false, badges, detail, action, menu = [] }: PlayerRowProps) {
  return (
    <li className="flex flex-wrap items-center gap-3 rounded-3xl bg-pastel-blue/15 p-3.5 dark:bg-dream-bg/60">
      <span
        aria-hidden="true"
        className={cn(
          'flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-lg font-black',
          online ? 'bg-emerald-200 text-emerald-900 dark:bg-emerald-500/30 dark:text-emerald-100' : 'bg-pastel-blue/50 text-ink dark:bg-dream-border dark:text-gray-100',
        )}
      >
        {name[0]?.toUpperCase() || '?'}
      </span>
      <div className="min-w-0 flex-1 basis-36">
        <p className="flex flex-wrap items-center gap-2 break-all text-base font-extrabold text-gray-800 dark:text-white">{name}{badges}</p>
        {detail && <div className="break-words text-sm text-gray-600 dark:text-gray-300">{detail}</div>}
      </div>
      <div className="ml-auto flex shrink-0 items-center gap-2">
        {action}
        {menu.some((item) => !item.hidden) && <ActionMenu items={menu} />}
      </div>
    </li>
  )
}

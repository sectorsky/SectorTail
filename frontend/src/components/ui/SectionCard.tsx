'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Card holding one subject of a page, with its heading and at most a few actions beside it.
 * JA: 画面の中の 1 つの話題をまとめるカード。見出しと、その横に置く少数の操作からなる。
 */
import { useId, type ComponentType, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface SectionCardProps {
  title: string
  icon?: ComponentType<{ size?: number; className?: string }>
  description?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
}

export default function SectionCard({ title, icon: Icon, description, actions, children, className }: SectionCardProps) {
  const titleId = useId()
  return (
    <section aria-labelledby={titleId} className={cn('card-puffy space-y-4 p-5 sm:p-6', className)}>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h2 id={titleId} className="flex items-center gap-2.5 text-lg font-extrabold text-gray-800 dark:text-white">
            {Icon && <Icon size={21} className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />}
            {title}
          </h2>
          {description && <p className="mt-1 text-sm text-gray-600 dark:text-gray-300">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
      </header>
      {children}
    </section>
  )
}

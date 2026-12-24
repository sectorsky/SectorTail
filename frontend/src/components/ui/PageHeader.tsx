// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Page heading with one sentence on what the page is for, and room for the main action.
 * JA: 画面の見出し。何をする画面かを一文で示し、主な操作を並べる。
 */
import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  description?: string
  actions?: ReactNode
}

export default function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-xl font-black text-gray-800 dark:text-white sm:text-2xl">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm font-medium text-gray-600 dark:text-gray-300">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 sm:shrink-0">{actions}</div>}
    </div>
  )
}

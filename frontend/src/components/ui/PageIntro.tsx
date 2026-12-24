// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: First row of a page: one sentence on what the page is for, and its main action. The page name itself is
 *     already shown in the top bar.
 * JA: 画面の最初の行。何をする画面かを一文で示し、主な操作を並べる。画面名は上部バーに表示済みのため含めない。
 */
import type { ReactNode } from 'react'

interface PageIntroProps {
  description: string
  actions?: ReactNode
}

export default function PageIntro({ description, actions }: PageIntroProps) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="min-w-0 max-w-3xl text-sm font-medium text-gray-600 dark:text-gray-300 sm:text-base">{description}</p>
      {actions && <div className="flex flex-wrap items-center gap-2.5 sm:shrink-0">{actions}</div>}
    </div>
  )
}

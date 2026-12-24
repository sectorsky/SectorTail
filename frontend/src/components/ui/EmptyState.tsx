'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Fills an empty screen with what it will hold and the first thing to do about it.
 * JA: 中身がまだない画面で、何が表示される場所かと、最初にすることを伝える。
 */
import type { ReactNode } from 'react'
import CastImage, { type CastPose } from '@/components/ui/CastImage'

interface EmptyStateProps {
  title: string
  description?: ReactNode
  pose?: CastPose
  actions?: ReactNode
}

export default function EmptyState({ title, description, pose = 'puzzled', actions }: EmptyStateProps) {
  return (
    <div className="card-puffy flex flex-col items-center gap-4 px-6 py-10 text-center">
      <CastImage pose={pose} className="h-36 w-auto sm:h-44" />
      <div className="max-w-md space-y-1.5">
        <h2 className="text-xl font-extrabold text-gray-800 dark:text-white">{title}</h2>
        {description && <p className="text-sm text-gray-600 dark:text-gray-300">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap justify-center gap-3">{actions}</div>}
    </div>
  )
}

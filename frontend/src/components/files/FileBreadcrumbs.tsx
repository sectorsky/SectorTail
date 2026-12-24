'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Path from the server folder down to the folder being shown. Every step can be clicked.
 * JA: サーバーのフォルダから、表示中のフォルダまでの道のり。どの階層にも戻れる。
 */
import { ChevronRight, Server } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Props {
  serverName: string
  currentPath: string
  label: string
  onNavigate: (path: string) => void
}

export default function FileBreadcrumbs({ serverName, currentPath, label, onNavigate }: Props) {
  const parts = currentPath.split('/').filter(Boolean)
  const steps = [{ name: serverName, path: '' }, ...parts.map((name, index) => ({ name, path: parts.slice(0, index + 1).join('/') }))]
  return (
    <nav aria-label={label}>
      <ol className="flex flex-wrap items-center gap-x-1 text-sm font-bold">
        {steps.map((step, index) => {
          const current = index === steps.length - 1
          return (
            <li key={step.path || 'root'} className="flex min-w-0 items-center gap-1">
              {index > 0 && <ChevronRight size={16} aria-hidden="true" className="shrink-0 text-gray-400" />}
              <button
                type="button"
                aria-current={current ? 'location' : undefined}
                onClick={() => onNavigate(step.path)}
                className={cn('inline-flex min-h-10 min-w-0 items-center gap-1.5 break-all rounded-xl px-2 text-left hover:bg-pastel-blue/20 dark:hover:bg-dream-border/50', current ? 'text-gray-800 dark:text-white' : 'text-blue-600 dark:text-dream-neon-blue')}
              >
                {index === 0 && <Server size={16} aria-hidden="true" className="shrink-0" />} {step.name}
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

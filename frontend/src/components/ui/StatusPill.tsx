'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server status label with the single color mapping for all seven states (DESIGN.md §2.3).
 * JA: サーバー状態のラベル。全 7 状態の配色をここだけで定義する（DESIGN.ja.md §2.3）。
 */
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

const STATUS_STYLES: Record<string, { pill: string; dot: string }> = {
  running: { pill: 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300', dot: 'bg-green-500' },
  stopped: { pill: 'bg-gray-100 text-gray-600 dark:bg-dream-bg dark:text-gray-300', dot: 'bg-gray-400' },
  starting: { pill: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/40 dark:text-yellow-300', dot: 'bg-yellow-500 animate-pulse' },
  stopping: { pill: 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300', dot: 'bg-orange-500 animate-pulse' },
  crashed: { pill: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300', dot: 'bg-red-500 animate-pulse' },
  lost: { pill: 'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300', dot: 'bg-purple-500' },
  installing: { pill: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300', dot: 'bg-blue-500 animate-pulse' },
}

export function StatusDot({ status, className }: { status: string; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn('inline-block h-2.5 w-2.5 shrink-0 rounded-full', (STATUS_STYLES[status] ?? STATUS_STYLES.stopped).dot, className)}
    />
  )
}

export default function StatusPill({ status, label, className }: { status: string; label?: string; className?: string }) {
  const { t } = useI18n()
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-extrabold',
        (STATUS_STYLES[status] ?? STATUS_STYLES.stopped).pill,
        className,
      )}
    >
      <StatusDot status={status} className="h-2 w-2" />
      {label ?? t(`server.status.${status}`)}
    </span>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows how far along a short guided flow is, in words and as a bar.
 * JA: 短い案内の中で、いま何番目の手順かを文字と帯で示す。
 */
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

export default function StepProgress({ current, total }: { current: number; total: number }) {
  const { t } = useI18n()
  return (
    <div className="flex items-center gap-3">
      <span className="shrink-0 text-sm font-extrabold text-blue-700 dark:text-dream-neon-blue">{t('ui.step_progress', { current, total })}</span>
      <span aria-hidden="true" className="flex max-w-48 flex-1 gap-1.5">
        {Array.from({ length: total }, (_, index) => (
          <span
            key={index}
            className={cn('h-2 flex-1 rounded-full', index < current ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink' : 'bg-pastel-blue/25 dark:bg-dream-border')}
          />
        ))}
      </span>
    </div>
  )
}

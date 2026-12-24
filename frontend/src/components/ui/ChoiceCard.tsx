'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One option of a question, large enough to tap, with a sentence on what choosing it means. Leave `selected` out
 *     when choosing moves straight on to the next screen; the card then shows an arrow instead of a radio mark.
 * JA: 質問に対する選択肢 1 つ。押しやすい大きさで、選ぶと何が起きるかを 1 文で添える。選ぶとすぐ次の画面へ進む場合は
 *     `selected` を省略し、選択の印の代わりに矢印を表示する。
 */
import type { ReactNode } from 'react'
import { Check, ChevronRight } from 'lucide-react'
import { cn } from '@/lib/utils'

interface ChoiceCardProps {
  selected?: boolean
  onSelect: () => void
  title: string
  description?: ReactNode
  icon?: ReactNode
  badge?: string
  disabled?: boolean
}

export default function ChoiceCard({ selected, onSelect, title, description, icon, badge, disabled = false }: ChoiceCardProps) {
  return (
    <button
      type="button"
      role={selected === undefined ? undefined : 'radio'}
      aria-checked={selected}
      disabled={disabled}
      onClick={onSelect}
      className={cn(
        'flex w-full items-start gap-3.5 rounded-3xl border-2 p-4 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50',
        selected
          ? 'border-blue-400 bg-pastel-blue/30 dark:border-dream-neon-blue dark:bg-dream-neon-blue/15'
          : 'border-pastel-blue/50 bg-white hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface/60 dark:hover:bg-dream-border/40',
      )}
    >
      {icon && <span aria-hidden="true" className="mt-0.5 shrink-0">{icon}</span>}
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-2 text-base font-extrabold leading-snug text-gray-800 dark:text-white">
          {title}
          {badge && <span className="rounded-full bg-pastel-pink px-2 text-xs font-black leading-5 text-ink">{badge}</span>}
        </span>
        {description && <span className="mt-1 block text-sm leading-relaxed text-gray-600 dark:text-gray-300">{description}</span>}
      </span>
      {selected === undefined ? (
        <ChevronRight size={20} aria-hidden="true" className="shrink-0 self-center text-gray-500 dark:text-gray-300" />
      ) : (
        <span
          aria-hidden="true"
          className={cn(
            'mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2',
            selected ? 'border-blue-500 bg-blue-500 text-white dark:border-dream-neon-blue dark:bg-dream-neon-blue dark:text-ink' : 'border-gray-300 dark:border-dream-border',
          )}
        >
          {selected && <Check size={15} strokeWidth={3} />}
        </span>
      )}
    </button>
  )
}

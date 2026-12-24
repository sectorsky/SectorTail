'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible "advanced settings" area. The closed heading lists what is inside, so nothing seems missing,
 *     and accounts that prefer it see every section open from the start.
 * JA: 折りたたみ式の「くわしい設定」。閉じた状態でも見出しに中身を示し、機能がないように見えることを防ぐ。
 *     個人設定で「いつも開く」を選んだ場合は、最初から開いて表示する。
 */
import { useEffect, useId, useState, type ReactNode } from 'react'
import { ChevronDown, SlidersHorizontal } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { cn } from '@/lib/utils'

interface AdvancedSectionProps {
  /** EN: Names of the settings inside, shown while closed. JA: 閉じた状態で表示する、中にある項目名。 */
  contents: string[]
  title?: string
  /** EN: Opens the section when it holds something that needs attention. JA: 確認が必要な内容を含む場合に開く。 */
  forceOpen?: boolean
  children: ReactNode
  className?: string
}

export default function AdvancedSection({ contents, title, forceOpen = false, children, className }: AdvancedSectionProps) {
  const { t } = useI18n()
  const { preferences } = useUiPreferences()
  const panelId = useId()
  const [choice, setChoice] = useState<boolean | null>(null)
  const open = choice ?? (preferences.advanced_open || forceOpen)
  // EN: Mount on first open and keep mounted afterwards, so unsaved input survives closing the section.
  // JA: 初めて開いたときに描画し、以降は保持する。閉じても入力途中の内容が失われない。
  const [mounted, setMounted] = useState(open)

  useEffect(() => {
    if (open) setMounted(true)
  }, [open])
  useEffect(() => {
    if (forceOpen) setChoice(null)
  }, [forceOpen])

  return (
    <section className={cn('rounded-3xl border border-pastel-blue/40 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg/40', className)}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setChoice(!open)}
        className="flex w-full items-center gap-3 rounded-3xl px-4 py-3.5 text-left sm:px-5"
      >
        <SlidersHorizontal size={18} className="shrink-0 text-blue-500 dark:text-dream-neon-blue" aria-hidden="true" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-extrabold text-gray-800 dark:text-white">{title ?? t('ui.advanced_title')}</span>
          {!open && contents.length > 0 && (
            <span className="mt-0.5 block text-xs font-semibold text-gray-500 dark:text-gray-300">{contents.join(t('ui.list_separator'))}</span>
          )}
        </span>
        <ChevronDown size={18} aria-hidden="true" className={cn('shrink-0 text-gray-500 transition-transform dark:text-gray-300', open && 'rotate-180')} />
      </button>
      <div id={panelId} hidden={!open} className="space-y-4 px-4 pb-5 pt-1 sm:px-5">
        {(mounted || open) && children}
      </div>
    </section>
  )
}

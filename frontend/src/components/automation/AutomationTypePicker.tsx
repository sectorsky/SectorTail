'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: First creation step choosing between a time-based and an event-based trigger.
 * JA: 作成の最初の手順として、時間ベースかイベントベースかを選ぶ画面。
 */

import { CalendarClock, ChevronRight, Zap } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import type { TriggerType } from '@/lib/automation'

const OPTIONS = [
  { type: 'schedule', icon: CalendarClock, tone: 'bg-pastel-blue/30 text-blue-600 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue' },
  { type: 'event', icon: Zap, tone: 'bg-pastel-pink/40 text-pink-600 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink' },
] as const

export default function AutomationTypePicker({ onSelect }: { onSelect: (type: TriggerType) => void }) {
  const { t } = useI18n()

  return (
    <div className="space-y-3">
      <p className="text-xs font-bold text-gray-600 dark:text-gray-300">{t('automation.type_picker.lead')}</p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {OPTIONS.map(({ type, icon: Icon, tone }) => (
          <button
            key={type}
            type="button"
            onClick={() => onSelect(type)}
            className="flex items-start gap-3 rounded-3xl border-2 border-pastel-blue/35 bg-white/80 p-4 text-left shadow-xs transition-all hover:-translate-y-0.5 hover:border-pastel-pink hover:shadow-puffy-pink sm:p-5 dark:border-dream-border dark:bg-dream-surface/70 dark:hover:border-dream-neon-pink"
          >
            <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${tone}`}>
              <Icon size={22} />
            </span>
            <span className="min-w-0 flex-1 space-y-1">
              <span className="block text-base font-black text-gray-800 dark:text-white">{t(`automation.type.${type}`)}</span>
              <span className="block text-xs leading-relaxed text-gray-500 dark:text-gray-300">
                {t(`automation.type_picker.${type}_desc`)}
              </span>
              <span className="block text-[11px] text-gray-400 dark:text-gray-400">{t(`automation.type_picker.${type}_example`)}</span>
            </span>
            <ChevronRight size={18} className="mt-3 shrink-0 text-gray-400" />
          </button>
        ))}
      </div>
    </div>
  )
}

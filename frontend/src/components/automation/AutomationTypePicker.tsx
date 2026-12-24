'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: First creation step choosing between a time-based and an event-based trigger.
 * JA: 作成の最初の手順として、時間ベースかイベントベースかを選ぶ画面。
 */

import { CalendarClock, Zap } from 'lucide-react'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { TriggerType } from '@/lib/automation'

export default function AutomationTypePicker({ onSelect }: { onSelect: (type: TriggerType) => void }) {
  const { t } = useI18n()
  const option = (type: TriggerType, icon: React.ReactNode) => (
    <ChoiceCard
      onSelect={() => onSelect(type)}
      title={t(`automation.type_picker.${type}_title`)}
      description={<>{t(`automation.type_picker.${type}_desc`)}<span className="mt-1 block">{t(`automation.type_picker.${type}_example`)}</span></>}
      icon={icon}
    />
  )
  return (
    <div className="grid gap-3">
      {option('schedule', <CalendarClock size={26} className="text-blue-600 dark:text-dream-neon-blue" />)}
      {option('event', <Zap size={26} className="text-pink-600 dark:text-dream-neon-pink" />)}
    </div>
  )
}

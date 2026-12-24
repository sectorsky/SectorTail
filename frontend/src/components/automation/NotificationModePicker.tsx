'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Three-way selector for what this automation shows in the in-app notification center.
 * JA: このオートメーションの結果を通知センターに表示する条件を選ぶ 3 択セレクター。
 */

import { Bell, BellOff, BellRing } from 'lucide-react'

import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import { NOTIFICATION_CENTER_MODES, type NotificationCenterMode } from '@/lib/automation'

const NOTIFICATION_MODE_ICONS = { always: Bell, on_error: BellRing, none: BellOff } as const

interface Props {
  value: NotificationCenterMode
  hasBackupTask: boolean
  onChange: (mode: NotificationCenterMode) => void
}

export default function NotificationModePicker({ value, hasBackupTask, onChange }: Props) {
  const { t } = useI18n()

  return (
    <section role="radiogroup" aria-label={t('automation.notify_mode.label')} className="space-y-2.5">
      <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('automation.notify_mode.label')}</h3>
      {NOTIFICATION_CENTER_MODES.map((mode) => {
        const Icon = NOTIFICATION_MODE_ICONS[mode]
        return (
          <ChoiceCard
            key={mode}
            selected={value === mode}
            onSelect={() => onChange(mode)}
            title={t(`automation.notify_mode.${mode}`)}
            description={t(`automation.notify_mode.${mode}_desc`)}
            icon={<Icon size={20} className="text-gray-600 dark:text-gray-300" />}
          />
        )
      })}
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('automation.notify_mode.scope_note')}</p>
      {hasBackupTask && value !== 'always' && (
        <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">{t('automation.notify_mode.backup_cancel_note')}</p>
      )}
    </section>
  )
}

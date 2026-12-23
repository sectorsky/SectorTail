'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Three-way selector for what this automation shows in the in-app notification center.
 * JA: このオートメーションの結果を通知センターに表示する条件を選ぶ 3 択セレクター。
 */

import { Bell, BellOff, BellRing } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { NOTIFICATION_CENTER_MODES, type NotificationCenterMode } from '@/lib/automation'

export const NOTIFICATION_MODE_ICONS = { always: Bell, on_error: BellRing, none: BellOff } as const

interface Props {
  value: NotificationCenterMode
  hasBackupTask: boolean
  onChange: (mode: NotificationCenterMode) => void
}

export default function NotificationModePicker({ value, hasBackupTask, onChange }: Props) {
  const { t } = useI18n()

  return (
    <fieldset className="min-w-0 space-y-2">
      <legend className="mb-1 text-xs font-bold text-gray-500 dark:text-gray-300">{t('automation.notify_mode.label')}</legend>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {NOTIFICATION_CENTER_MODES.map((mode) => {
          const Icon = NOTIFICATION_MODE_ICONS[mode]
          const active = value === mode
          return (
            <label
              key={mode}
              className={`flex cursor-pointer items-start gap-2 rounded-2xl border-2 px-3 py-2.5 text-xs transition ${
                active
                  ? 'border-pastel-pink bg-pastel-pink/20 text-gray-800 dark:border-dream-neon-pink dark:bg-dream-neon-pink/15 dark:text-white'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
              }`}
            >
              <input
                type="radio"
                name="notification-center-mode"
                value={mode}
                checked={active}
                onChange={() => onChange(mode)}
                className="sr-only"
              />
              <Icon size={15} className="mt-0.5 shrink-0" />
              <span className="min-w-0">
                <span className="block font-black">{t(`automation.notify_mode.${mode}`)}</span>
                <span className="block text-[11px] leading-snug opacity-80">{t(`automation.notify_mode.${mode}_desc`)}</span>
              </span>
            </label>
          )
        })}
      </div>
      <p className="text-[11px] leading-relaxed text-gray-400 dark:text-gray-400">{t('automation.notify_mode.scope_note')}</p>
      {hasBackupTask && value !== 'always' && (
        <p className="rounded-2xl bg-amber-50 px-3 py-2 text-[11px] text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
          {t('automation.notify_mode.backup_cancel_note')}
        </p>
      )}
    </fieldset>
  )
}

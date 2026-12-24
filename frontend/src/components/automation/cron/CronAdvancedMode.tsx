'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cron advanced mode editor configuring individual fields (second, minute, hour, day, month, weekday, year).
 * JA: 各フィールド（秒、分、時、日、月、曜日、年）を個別に指定する Cron 詳細設定エディター。
 */

import { useI18n } from '@/contexts/I18nContext'
import CronFieldEditor from './CronFieldEditor'
import type { CronFieldsState } from '@/lib/automation'

interface Props {
  fields: CronFieldsState
  onChange: (next: CronFieldsState) => void
}

export default function CronAdvancedMode({ fields, onChange }: Props) {
  const { t } = useI18n()
  const set = (key: keyof CronFieldsState) => (val: any) => onChange({ ...fields, [key]: val })
  const items: { key: keyof CronFieldsState; label: string }[] = [
    { key: 'second', label: t('automation.cron_field.second') },
    { key: 'minute', label: t('automation.cron_field.minute') },
    { key: 'hour', label: t('automation.cron_field.hour') },
    { key: 'day', label: t('automation.cron_field.day') },
    { key: 'month', label: t('automation.cron_field.month') },
    { key: 'weekday', label: t('automation.cron_field.weekday') },
    { key: 'year', label: t('automation.cron_field.year') },
  ]
  return (
    <div className="space-y-3">
      {items.map((item) => (
        <div
          key={item.key}
          className="rounded-2xl border border-pastel-blue/30 bg-white/60 p-3 dark:border-dream-border dark:bg-dream-bg/60"
        >
          <div className="mb-2 text-sm font-bold text-gray-700 dark:text-gray-100">{item.label}</div>
          <CronFieldEditor fieldKey={item.key} spec={fields[item.key]} onChange={set(item.key)} />
        </div>
      ))}
    </div>
  )
}

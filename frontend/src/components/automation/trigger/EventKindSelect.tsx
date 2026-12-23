'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Event selector grouped by category, shared by triggers and "recently occurred" conditions.
 * JA: トリガーと「直近に発生」条件で共用する、カテゴリ別のイベント選択欄。
 */

import { useI18n } from '@/contexts/I18nContext'
import type { AutomationDefinitions } from '@/lib/automation'

interface Props {
  value: string
  defs: AutomationDefinitions
  inputCls: string
  exclude?: string
  onChange: (kind: string) => void
}

export default function EventKindSelect({ value, defs, inputCls, exclude, onChange }: Props) {
  const { t } = useI18n()

  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label={t('automation.trigger.event_kind')} className={`${inputCls} w-full`}>
      {defs.event_categories.map((category) => {
        const kinds = defs.events.filter((item) => item.category === category.id && item.id !== exclude)
        return kinds.length > 0 ? (
          <optgroup key={category.id} label={t(category.label_key)}>
            {kinds.map((item) => (
              <option key={item.id} value={item.id}>{t(item.label_key)}</option>
            ))}
          </optgroup>
        ) : null
      })}
    </select>
  )
}

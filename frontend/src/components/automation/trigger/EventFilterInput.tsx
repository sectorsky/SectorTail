'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Optional filter narrowing an event to a player, log text, external value, or another automation.
 * JA: イベントをプレイヤー・ログ文字列・外部値・他のオートメーションへ絞り込む任意フィルター。
 */

import { useI18n } from '@/contexts/I18nContext'
import type { AutomationProfileLite, EventFilter, EventKindDef } from '@/lib/automation'

const OPERATORS: Record<NonNullable<EventKindDef['filter']>, string[]> = {
  player: ['eq', 'one_of', 'none_of', 'contains', 'starts_with', 'regex'],
  text: ['contains', 'regex'],
  value: ['eq', 'ne', 'ge', 'le', 'contains', 'one_of', 'regex'],
  automation: ['eq'],
}

interface Props {
  eventDef?: EventKindDef
  value: EventFilter | null
  automations: AutomationProfileLite[]
  inputCls: string
  onChange: (next: EventFilter | null) => void
}

export default function EventFilterInput({ eventDef, value, automations, inputCls, onChange }: Props) {
  const { t } = useI18n()
  const kind = eventDef?.filter
  if (!kind) return null

  const operators = OPERATORS[kind]
  const operator = value?.operator ?? operators[0]
  const text = Array.isArray(value?.value) ? value.value.join(', ') : String(value?.value ?? '')
  const update = (nextOperator: string, nextValue: string) =>
    onChange(nextValue === '' ? (nextOperator === operators[0] ? null : { operator: nextOperator, value: '' }) : { operator: nextOperator, value: nextValue })

  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="text-[11px] font-bold text-gray-500 dark:text-gray-300">
        {t(`automation.event_filter.${kind}`)}
        {eventDef.filter_required ? ' *' : ` (${t('automation.event_filter.optional')})`}
      </span>
      {kind === 'automation' ? (
        <select value={text} onChange={(e) => update('eq', e.target.value)} aria-label={t('automation.event_filter.automation')} className={`${inputCls} w-full`}>
          <option value="">{t('automation.event_filter.any_automation')}</option>
          {automations.map((item) => (
            <option key={item.id} value={item.id}>{item.name}</option>
          ))}
          {text && !automations.some((item) => item.id === text) && <option value={text}>{text}</option>}
        </select>
      ) : (
        <div className="flex min-w-0 flex-wrap gap-1.5">
          <select value={operator} onChange={(e) => update(e.target.value, text)} aria-label={t('automation.tooltip_aria_operator')} className={inputCls}>
            {operators.map((id) => (
              <option key={id} value={id}>{t(`automation.op.${id}`)}</option>
            ))}
          </select>
          <input
            value={text}
            onChange={(e) => update(operator, e.target.value)}
            aria-label={t(`automation.event_filter.${kind}`)}
            placeholder={t(`automation.event_filter.${kind}_placeholder`)}
            className={`${inputCls} min-w-0 flex-1 basis-36`}
          />
        </div>
      )}
    </div>
  )
}

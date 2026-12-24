'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Fields for "event X occurred / did not occur within N seconds" conditions.
 * JA: 「直近 N 秒以内にイベントが発生した／していない」条件の入力欄。
 */

import { useI18n } from '@/contexts/I18nContext'
import { STATE_CHANGED, type AutomationDefinitions, type AutomationProfileLite, type ConditionLeaf, type EventKindDef } from '@/lib/automation'
import NumberDraftInput from '../NumberDraftInput'
import EventFilterInput from '../trigger/EventFilterInput'
import EventKindSelect from '../trigger/EventKindSelect'

interface Props {
  leaf: ConditionLeaf
  defs: AutomationDefinitions
  eventDef?: EventKindDef
  automations: AutomationProfileLite[]
  inputCls: string
  onChange: (patch: Partial<ConditionLeaf>) => void
}

export default function RecentEventFields({ leaf, defs, eventDef, automations, inputCls, onChange }: Props) {
  const { t } = useI18n()

  const changeKind = (kind: string) => {
    const next = defs.events.find((item) => item.id === kind)
    onChange({ kind, filter: next?.filter === eventDef?.filter ? leaf.filter : null })
  }

  return (
    <div className="mt-2 grid gap-2 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <EventKindSelect value={leaf.kind} defs={defs} inputCls={inputCls} exclude={STATE_CHANGED} onChange={changeKind} />
      </div>
      <div className="flex min-w-0 flex-wrap items-center gap-1.5 text-sm text-gray-600 dark:text-gray-300">
        <span>{t('automation.recent_event.within')}</span>
        <NumberDraftInput
          value={leaf.within_seconds}
          onChange={(n) => onChange({ within_seconds: n })}
          min={1}
          className={`${inputCls} w-24`}
          ariaLabel={t('automation.recent_event.within_label')}
        />
        <span>{t('automation.trigger.seconds_unit')}</span>
      </div>
      <select
        value={leaf.negate ? 'absent' : 'present'}
        onChange={(e) => onChange({ negate: e.target.value === 'absent' })}
        aria-label={t('automation.recent_event.presence_label')}
        className={`${inputCls} w-full`}
      >
        <option value="present">{t('automation.recent_event.occurred')}</option>
        <option value="absent">{t('automation.recent_event.not_occurred')}</option>
      </select>
      {!leaf.negate && (
        <label className="flex min-w-0 flex-wrap items-center gap-1.5 text-sm text-gray-600 dark:text-gray-300">
          <span>{t('automation.recent_event.min_count')}</span>
          <NumberDraftInput
            value={leaf.occurrences || 1}
            onChange={(n) => onChange({ occurrences: n > 1 ? n : 0 })}
            min={1}
            className={`${inputCls} w-20`}
            ariaLabel={t('automation.recent_event.min_count')}
          />
        </label>
      )}
      <EventFilterInput eventDef={eventDef} value={leaf.filter} automations={automations} inputCls={inputCls} onChange={(filter) => onChange({ filter })} />
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: "When" editor for event triggers; the automation runs whenever any listed event occurs.
 * JA: イベントトリガーの編集欄。一覧のいずれかが発生するたびに実行される。
 */

import { Plus } from 'lucide-react'
import { Fragment } from 'react'

import { useI18n } from '@/contexts/I18nContext'
import {
  newEventSpec,
  type AutomationDefinitions,
  type AutomationProfileLite,
  type EventTrigger,
} from '@/lib/automation'
import EventSpecCard from './EventSpecCard'
import type { ServerOption } from './ServerPicker'

const MAX_EVENTS = 20

interface Props {
  trigger: EventTrigger
  defs: AutomationDefinitions
  servers: ServerOption[]
  serverId?: string
  automations: AutomationProfileLite[]
  onChange: (next: EventTrigger) => void
}

export default function EventTriggerEditor({ trigger, defs, servers, serverId, automations, onChange }: Props) {
  const { t } = useI18n()
  const { events } = trigger
  const setEvents = (next: EventTrigger['events']) => onChange({ ...trigger, events: next })

  return (
    <div className="space-y-2">
      <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-300">{t('automation.trigger.events_help')}</p>
      {events.map((spec, index) => (
        <Fragment key={spec.id}>
          {index > 0 && (
            <p className="text-center text-sm font-extrabold text-pink-500 dark:text-dream-neon-pink">{t('automation.trigger.or')}</p>
          )}
          <EventSpecCard
            spec={spec}
            defs={defs}
            servers={servers}
            serverId={serverId}
            automations={automations}
            canRemove={events.length > 1}
            onChange={(next) => setEvents(events.map((item) => (item.id === spec.id ? next : item)))}
            onRemove={() => setEvents(events.filter((item) => item.id !== spec.id))}
          />
        </Fragment>
      ))}
      <button
        type="button"
        disabled={events.length >= MAX_EVENTS}
        onClick={() => setEvents([...events, newEventSpec('player.leave', events[0]?.target_server_id)])}
        className="btn-plain inline-flex min-h-12 w-full items-center justify-center gap-2 px-5 text-base disabled:opacity-50"
      >
        <Plus size={16} /> {t('automation.trigger.add_event')}
      </button>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for one registered event: kind, target server, filter, and refire limits.
 * JA: 登録イベント 1 件の種別・対象サーバー・絞り込み・再発火制限を編集するカード。
 */

import { Trash2 } from 'lucide-react'

import Field, { INPUT_CLASS as INPUT_CLS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import {
  defaultConditions,
  STATE_CHANGED,
  type AutomationDefinitions,
  type AutomationProfileLite,
  type EventSpec,
} from '@/lib/automation'
import ConditionGroupEditor from '../conditions/ConditionGroupEditor'
import NumberDraftInput from '../NumberDraftInput'
import EventFilterInput from './EventFilterInput'
import EventKindSelect from './EventKindSelect'
import ServerPicker, { type ServerOption } from './ServerPicker'


interface Props {
  spec: EventSpec
  defs: AutomationDefinitions
  servers: ServerOption[]
  serverId?: string
  automations: AutomationProfileLite[]
  canRemove: boolean
  onChange: (next: EventSpec) => void
  onRemove: () => void
}

export default function EventSpecCard({ spec, defs, servers, serverId, automations, canRemove, onChange, onRemove }: Props) {
  const { t } = useI18n()
  const eventDef = defs.events.find((item) => item.id === spec.kind)
  const isState = spec.kind === STATE_CHANGED
  const needsServer = !serverId && (eventDef?.scope === 'server' || eventDef?.scope === 'any')
  const update = (patch: Partial<EventSpec>) => onChange({ ...spec, ...patch })

  const changeKind = (kind: string) => {
    const next = defs.events.find((item) => item.id === kind)
    onChange({
      ...spec,
      kind,
      filter: next?.filter === eventDef?.filter ? spec.filter : null,
      condition: kind === STATE_CHANGED ? (spec.condition ?? defaultConditions()) : null,
      repeat_interval_seconds: 0,
      target_server_id: next?.scope === 'server' || next?.scope === 'any' ? spec.target_server_id : '',
    })
  }

  return (
    <section className="space-y-4 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1 space-y-1">
          <EventKindSelect value={spec.kind} defs={defs} inputCls={INPUT_CLS} onChange={changeKind} />
          <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-300">{t(`automation.event_desc.${spec.kind}`)}</p>
        </div>
        {canRemove && (
          <button
            type="button"
            onClick={onRemove}
            aria-label={t('automation.trigger.remove_event')}
            title={t('automation.trigger.remove_event')}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-red-600 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10"
          >
            <Trash2 size={16} />
          </button>
        )}
      </div>

      {(needsServer || eventDef?.filter) && (
        <div className="grid gap-4">
          {needsServer && (
            <ServerPicker
              value={spec.target_server_id}
              servers={servers}
              required={eventDef?.scope === 'server'}
              inputCls={INPUT_CLS}
              onChange={(id) => update({ target_server_id: id })}
            />
          )}
          <EventFilterInput eventDef={eventDef} value={spec.filter} automations={automations} inputCls={INPUT_CLS} onChange={(filter) => update({ filter })} />
        </div>
      )}

      {isState && spec.condition && (
        <ConditionGroupEditor
          group={spec.condition}
          defs={defs}
          automationProfiles={automations}
          servers={servers}
          serverId={serverId}
          allowEdge
          onChange={(condition) => update({ condition })}
        />
      )}

      <Field
        className="max-w-md"
        label={`${t(isState ? 'automation.trigger.repeat_interval' : 'automation.trigger.cooldown')} (${t('automation.trigger.seconds_unit')})`}
        hint={t(isState ? 'automation.trigger.repeat_interval_help' : 'automation.trigger.cooldown_help')}
      >
        <NumberDraftInput
          value={isState ? spec.repeat_interval_seconds : spec.cooldown_seconds}
          onChange={(n) => update(isState ? { repeat_interval_seconds: n } : { cooldown_seconds: n })}
          min={0}
          className={INPUT_CLS}
          placeholder="0"
          ariaLabel={t(isState ? 'automation.trigger.repeat_interval' : 'automation.trigger.cooldown')}
        />
      </Field>
    </section>
  )
}

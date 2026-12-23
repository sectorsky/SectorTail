'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Active tab panel of the automation editor with a live summary beside it.
 * JA: オートメーション編集画面の選択中タブの内容と、その横に並ぶライブ要約。
 */

import { CalendarClock, Zap } from 'lucide-react'

import AutomationPreviewPanel from '@/components/automation/AutomationPreviewPanel'
import AutomationScheduleTab from '@/components/automation/AutomationScheduleTab'
import AutomationTaskList from '@/components/automation/AutomationTaskList'
import ConditionGroupEditor from '@/components/automation/conditions/ConditionGroupEditor'
import ExecutionControlEditor from '@/components/automation/ExecutionControlEditor'
import NotificationModePicker from '@/components/automation/NotificationModePicker'
import EventTriggerEditor from '@/components/automation/trigger/EventTriggerEditor'
import type { AutomationForm } from '@/components/automation/useAutomationProfileForm'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { PlaceholderAvailabilityProvider } from '@/contexts/PlaceholderAvailabilityContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { resolveEffectiveTimezone, type AutomationFormTabId, type TriggerType } from '@/lib/automation'
import { findUnfillablePlaceholders } from '@/lib/discordHelpers'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

const TRIGGER_TYPES = [
  { type: 'schedule', icon: CalendarClock },
  { type: 'event', icon: Zap },
] as const

interface Props {
  tab: AutomationFormTabId
  form: AutomationForm
  servers: any[]
  backupProfiles: any[]
  serverId?: string
  onRequestTypeChange: (type: TriggerType) => void
}

export default function AutomationProfileFormBody({ tab, form, servers, backupProfiles, serverId, onRequestTypeChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const { state, definitions, preview, update, updateDefinition } = form
  const { trigger, conditions, execution } = state.definition
  const scheduleTz = trigger.type === 'schedule' ? trigger.timezone : ''
  const unfillable = findUnfillablePlaceholders(state.tasks, preview?.context ?? null)

  return (
    <>
      <div className="min-w-0 space-y-3">
        {(tab === 'trigger' || tab === 'conditions' || tab === 'tasks') && (
          <div className="space-y-0.5">
            <h3 className="text-sm font-black text-gray-700 dark:text-gray-100">{t(`automation.tab_help.${tab}_title`)}</h3>
            <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-300">{t(`automation.tab_help.${tab}_desc`)}</p>
          </div>
        )}
        {tab === 'basic' && (
          <div className="space-y-4">
            <label className="block">
              <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('automation.profile_name')} *</span>
              <input
                required
                maxLength={128}
                value={state.name}
                onChange={(e) => update({ name: e.target.value })}
                className={INPUT_CLS}
                placeholder={t('automation.profile_name_placeholder')}
              />
            </label>
            <label className="flex cursor-pointer items-center gap-3 rounded-2xl border border-pastel-blue/30 bg-white/70 px-4 py-3 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              <input type="checkbox" checked={state.is_enabled} onChange={(e) => update({ is_enabled: e.target.checked })} className="h-5 w-5 accent-pink-500" />
              <span>{t('automation.enabled')}</span>
            </label>
            <NotificationModePicker
              value={state.notification_center_mode}
              hasBackupTask={state.tasks.some((task) => task.task_type === 'backup_run_profile')}
              onChange={(mode) => update({ notification_center_mode: mode })}
            />
          </div>
        )}

        {tab === 'trigger' && (
          <div className="space-y-3">
            <div role="radiogroup" aria-label={t('automation.trigger.type_label')} className="grid grid-cols-2 gap-1.5 rounded-2xl bg-pastel-blue/15 p-1 dark:bg-dream-bg/60">
              {TRIGGER_TYPES.map(({ type, icon: Icon }) => (
                <button
                  key={type}
                  type="button"
                  role="radio"
                  aria-checked={trigger.type === type}
                  onClick={() => onRequestTypeChange(type)}
                  className={`flex items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-xs font-black transition ${
                    trigger.type === type
                      ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white'
                      : 'text-gray-500 hover:bg-white/50 dark:text-gray-300 dark:hover:bg-dream-surface/50'
                  }`}
                >
                  <Icon size={14} /> {t(`automation.type.${type}`)}
                </button>
              ))}
            </div>
            {trigger.type === 'schedule' ? (
              <AutomationScheduleTab
                schedule={trigger}
                presets={definitions?.cron_presets ?? []}
                scheduleKinds={definitions?.schedule_kinds}
                onChange={(next) => updateDefinition({ trigger: next })}
              />
            ) : definitions ? (
              <EventTriggerEditor
                trigger={trigger}
                defs={definitions}
                servers={servers}
                serverId={serverId}
                automations={form.automationProfiles}
                onChange={(next) => updateDefinition({ trigger: next })}
              />
            ) : (
              <LoadingSpinner className="py-12" />
            )}
          </div>
        )}

        {tab === 'conditions' &&
          (definitions ? (
            <ConditionGroupEditor
              group={conditions}
              defs={definitions}
              automationProfiles={form.automationProfiles}
              servers={servers}
              serverId={serverId}
              onChange={(next) => updateDefinition({ conditions: next })}
            />
          ) : (
            <LoadingSpinner className="py-12" />
          ))}

        {tab === 'execution' && (
          <ExecutionControlEditor
            value={execution}
            servers={servers}
            timezone={resolveEffectiveTimezone(scheduleTz, globalTz)}
            onChange={(next) => updateDefinition({ execution: next })}
          />
        )}

        {tab === 'tasks' && (
          <PlaceholderAvailabilityProvider value={preview?.context ?? null}>
            {unfillable.length > 0 && (
              <p role="alert" className="rounded-2xl bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
                {t('automation.placeholder_unfillable', { tokens: unfillable.join(' ') })}
              </p>
            )}
            <AutomationTaskList
              tasks={state.tasks}
              servers={servers}
              backupProfiles={backupProfiles}
              serverId={serverId}
              taskDefs={form.taskDefs}
              taskCategories={form.taskCategories}
              taskMeta={form.taskMeta}
              credentials={form.credentials}
              automationProfiles={form.automationProfiles}
              discordTemplates={form.discordTemplates}
              onChange={(next) => update({ tasks: next })}
            />
          </PlaceholderAvailabilityProvider>
        )}

        {form.defsError && (
          <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500 dark:bg-red-500/10">{t('automation.definitions_load_error')}</p>
        )}
      </div>

      {tab !== 'tasks' && (
        <div className="min-w-0">
          <AutomationPreviewPanel
            definition={state.definition}
            definitions={definitions}
            servers={servers}
            nextRuns={preview?.next_runs ?? []}
            hasError={form.previewError}
            isAdminMode={!serverId}
          />
        </div>
      )}
    </>
  )
}

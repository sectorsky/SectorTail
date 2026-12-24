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
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { PlaceholderAvailabilityProvider } from '@/contexts/PlaceholderAvailabilityContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { resolveEffectiveTimezone, type AutomationFormTabId, type TriggerType } from '@/lib/automation'
import { findUnfillablePlaceholders } from '@/lib/discordHelpers'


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
  groupId?: string
  onRequestTypeChange: (type: TriggerType) => void
}

export default function AutomationProfileFormBody({ tab, form, servers, backupProfiles, serverId, groupId, onRequestTypeChange }: Props) {
  const { t } = useI18n()
  const { timezone: globalTz } = useAppSettings()
  const { state, definitions, preview, update, updateDefinition } = form
  const { trigger, conditions, execution } = state.definition
  const scheduleTz = trigger.type === 'schedule' ? trigger.timezone : ''
  const unfillable = findUnfillablePlaceholders(state.tasks, preview?.context ?? null)

  return (
    <>
      <div className="min-w-0 space-y-4">
        {(tab === 'trigger' || tab === 'conditions' || tab === 'tasks') && (
          <div className="space-y-1">
            <h3 className="text-lg font-extrabold text-gray-800 dark:text-white">{t(`automation.tab_help.${tab}_title`)}</h3>
            <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-300">{t(`automation.tab_help.${tab}_desc`)}</p>
          </div>
        )}
        {tab === 'basic' && (
          <div className="space-y-4">
            <Field label={t('automation.profile_name')}>
              <input required maxLength={128} value={state.name} onChange={(e) => update({ name: e.target.value })} className={INPUT_CLASS} placeholder={t('automation.profile_name_placeholder')} />
            </Field>
            <Switch checked={state.is_enabled} onChange={(is_enabled) => update({ is_enabled })} label={t('automation.enabled_label')} description={t('automation.enabled_hint')} />
            <NotificationModePicker
              value={state.notification_center_mode}
              hasBackupTask={state.tasks.some((task) => task.task_type === 'backup_run_profile')}
              onChange={(mode) => update({ notification_center_mode: mode })}
            />
          </div>
        )}

        {tab === 'trigger' && (
          <div className="space-y-3">
            <SegmentedTabs
              label={t('automation.trigger.type_label')}
              value={trigger.type}
              onChange={onRequestTypeChange}
              options={TRIGGER_TYPES.map(({ type, icon }) => ({ key: type, label: t(`automation.type.${type}`), icon }))}
              className="w-full"
            />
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
              <p role="alert" className="rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
                {t('automation.placeholder_unfillable', { tokens: unfillable.join(' ') })}
              </p>
            )}
            <AutomationTaskList
              tasks={state.tasks}
              servers={servers}
              backupProfiles={backupProfiles}
              serverId={serverId}
              groupId={groupId}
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
          <p className="rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-700 dark:text-red-200 dark:bg-red-500/10">{t('automation.definitions_load_error')}</p>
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

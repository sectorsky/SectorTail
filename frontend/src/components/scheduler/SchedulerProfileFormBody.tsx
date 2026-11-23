'use client'

/**
 * EN: Tabbed form body and preview sidebar inside the scheduler profile editor modal.
 * JA: スケジューラプロファイル編集モーダル内のタブ切替フォーム本体およびプレビューサイドバー。
 */

import LoadingSpinner from '@/components/LoadingSpinner'
import ExecutionControlEditor from '@/components/scheduler/ExecutionControlEditor'
import SchedulerPreviewPanel from '@/components/scheduler/SchedulerPreviewPanel'
import SchedulerScheduleTab from '@/components/scheduler/SchedulerScheduleTab'
import SchedulerTaskList from '@/components/scheduler/SchedulerTaskList'
import TargetsEditor from '@/components/scheduler/TargetsEditor'
import ConditionGroupEditor from '@/components/scheduler/conditions/ConditionGroupEditor'
import type {
  SchedulerFormState,
  SchedulerModalTab,
} from '@/components/scheduler/useSchedulerProfileForm'
import { useI18n } from '@/contexts/I18nContext'
import type {
  CronPresetDef,
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  NormalizedProfileConfig,
  SchedulerDefinitions,
  SchedulerProfileLite,
  SchedulerTaskItem,
  TaskCategoryDef,
  TaskCommonMetaDefaults,
  TaskDefinition,
} from '@/lib/scheduler'

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface SchedulerProfileFormBodyProps {
  tab: SchedulerModalTab
  state: SchedulerFormState
  definitions: SchedulerDefinitions | null
  defsError: string | null
  presetOptions: CronPresetDef[]
  taskDefs: TaskDefinition[]
  taskCategories: TaskCategoryDef[]
  taskMeta: TaskCommonMetaDefaults
  credentials: DiscordCredentialSetSafe[]
  schedulerProfiles: SchedulerProfileLite[]
  discordTemplates: DiscordTemplateDef[]
  servers: any[]
  backupProfiles: any[]
  serverId?: string
  isAdminMode: boolean
  update: (patch: Partial<SchedulerFormState>) => void
  updateConfig: (patch: Partial<NormalizedProfileConfig>) => void
}

/**
 * EN: Render active tab panel (basic/schedule/conditions/execution/targets/tasks) alongside schedule preview.
 * JA: 選択中タブの設定パネル（基本/スケジュール/条件/実行制御/対象/タスク）とプレビューを描画する。
 */
export default function SchedulerProfileFormBody({
  tab,
  state,
  definitions,
  defsError,
  presetOptions,
  taskDefs,
  taskCategories,
  taskMeta,
  credentials,
  schedulerProfiles,
  discordTemplates,
  servers,
  backupProfiles,
  serverId,
  isAdminMode,
  update,
  updateConfig,
}: SchedulerProfileFormBodyProps) {
  const { t } = useI18n()

  return (
    <>
      <div className="min-w-0 space-y-3">
        {tab === 'basic' && (
          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
                {t('scheduler.profile_name')} *
              </label>
              <input
                required
                value={state.name}
                onChange={(e) => update({ name: e.target.value })}
                className={INPUT_CLS}
                placeholder={t('scheduler.profile_name_placeholder')}
              />
            </div>
            <label className="flex cursor-pointer items-center gap-3 rounded-2xl border border-pastel-blue/30 bg-white/70 px-4 py-3 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              <input
                type="checkbox"
                checked={state.is_enabled}
                onChange={(e) => update({ is_enabled: e.target.checked })}
                className="h-5 w-5 accent-pink-500"
              />
              <span>{t('scheduler.enabled')}</span>
            </label>
            {defsError && (
              <p className="rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-500 dark:bg-red-500/10">
                {t('scheduler.definitions_load_error')}
              </p>
            )}
          </div>
        )}

        {tab === 'schedule' && (
          <SchedulerScheduleTab
            config={state.config}
            presets={presetOptions}
            scheduleKinds={definitions?.schedule_kinds}
            onChange={(patch) => updateConfig(patch)}
          />
        )}

        {tab === 'conditions' &&
          (definitions ? (
            <ConditionGroupEditor
              group={state.config.conditions}
              defs={definitions}
              schedulerProfiles={schedulerProfiles}
              servers={servers}
              onChange={(next) => updateConfig({ conditions: next })}
            />
          ) : (
            <LoadingSpinner className="py-12" />
          ))}

        {tab === 'execution' && (
          <ExecutionControlEditor
            value={state.config.execution}
            servers={servers}
            isAdminMode={isAdminMode}
            onChange={(next) => updateConfig({ execution: next })}
          />
        )}

        {tab === 'targets' && isAdminMode && (
          <TargetsEditor
            value={state.config.targets}
            servers={servers}
            onChange={(next) => updateConfig({ targets: next })}
          />
        )}

        {tab === 'tasks' && (
          <SchedulerTaskList
            tasks={state.tasks}
            servers={servers}
            backupProfiles={backupProfiles}
            serverId={serverId}
            taskDefs={taskDefs}
            taskCategories={taskCategories}
            taskMeta={taskMeta}
            credentials={credentials}
            schedulerProfiles={schedulerProfiles}
            discordTemplates={discordTemplates}
            onChange={(next: SchedulerTaskItem[]) => update({ tasks: next })}
          />
        )}
      </div>

      <div className="min-w-0 space-y-3">
        <SchedulerPreviewPanel
          config={state.config}
          serverId={serverId}
          definitions={definitions}
          isAdminMode={isAdminMode}
        />
      </div>
    </>
  )
}

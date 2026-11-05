'use client'

/**
 * EN: Modal dialog managing scheduler profiles across schedule, conditions, execution, targets, and tasks.
 * JA: スケジュール、発火条件、実行制御、対象サーバー、およびタスクを統括するプロファイル編集モーダル。
 */

import { motion } from 'framer-motion'
import { Calendar, Filter, ListOrdered, Save, Server, Settings, ShieldCheck, X } from 'lucide-react'
import { useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import ConditionGroupEditor from './conditions/ConditionGroupEditor'
import ExecutionControlEditor from './ExecutionControlEditor'
import SchedulerPreviewPanel from './SchedulerPreviewPanel'
import SchedulerScheduleTab from './SchedulerScheduleTab'
import SchedulerTaskList from './SchedulerTaskList'
import TargetsEditor from './TargetsEditor'
import { useSchedulerProfileForm } from './useSchedulerProfileForm'
import {
  findTaskDefinition,
  visibleFieldsForParams,
} from '@/lib/scheduler/taskDefinitions'

interface Props {
  profile?: any
  serverId?: string
  servers: any[]
  backupProfiles: any[]
  onSave: (data: any) => void
  onClose: () => void
}

const TAB_ACTIVE =
  'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
const TAB_IDLE =
  'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'
const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

type Tab = 'basic' | 'schedule' | 'conditions' | 'execution' | 'targets' | 'tasks'

/**
 * EN: Checks whether a value is blank (null, undefined, whitespace string, or empty array).
 * JA: 値が未入力（null、undefined、空文字、または空配列）であるかを判定する。
 */
function isBlank(v: any): boolean {
  if (v === null || v === undefined) return true
  if (typeof v === 'string') return v.trim() === ''
  if (Array.isArray(v)) return v.length === 0
  return false
}

export default function SchedulerProfileModal({
  profile,
  serverId,
  servers,
  backupProfiles,
  onSave,
  onClose,
}: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<Tab>('basic')
  const {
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
    update,
    updateConfig,
    buildSubmitPayload,
  } = useSchedulerProfileForm(profile, serverId)

  /**
   * EN: Validates required inputs across all tabs upon profile submission.
   * JA: プロファイル保存時に全タブ横断で必須項目の入力を検証する。
   */
  const validateForSubmit = (): string | null => {
    const sched = state.config.schedule
    if (sched.kind === 'interval') {
      const n = Number(sched.interval_seconds)
      if (!Number.isFinite(n) || n < 1) {
        setTab('schedule')
        return t('scheduler.interval_seconds_required')
      }
    }
    if (sched.kind === 'once') {
      if (!sched.run_at) {
        setTab('schedule')
        return t('scheduler.run_at_required')
      }
    }

    // タスクタブ: 各タスクの必須チェック
    const context = serverId ? 'server' : 'global'
    for (let i = 0; i < state.tasks.length; i++) {
      const task = state.tasks[i]
      // 有効/無効が無効化されたタスクはスキップ (= 実行されないため必須にしない)
      if (task.enabled === false) continue
      if (!task.task_type) {
        setTab('tasks')
        return t('scheduler.task_type_required', { index: i + 1 })
      }
      const def = findTaskDefinition(taskDefs, task.task_type)
      if (!def) {
        setTab('tasks')
        return t('scheduler.task_type_unknown', { index: i + 1 })
      }
      const fields = visibleFieldsForParams(def.schema, context, task.params || {})
      for (const field of fields) {
        if (!field.required) continue
        // server_id だけは task.server_id を参照、他は params から
        const v =
          field.name === 'server_id'
            ? task.server_id
            : (task.params || {})[field.name]
        if (isBlank(v)) {
          setTab('tasks')
          return t('scheduler.task_field_required', {
            index: i + 1,
            field: t(field.label_key),
          })
        }
      }
    }
    return null
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const err = validateForSubmit()
    if (err) {
      toast.error(err)
      return
    }
    onSave(buildSubmitPayload())
  }

  const isAdminMode = !serverId
  const tabs: { id: Tab; label: string; icon: any; show: boolean }[] = [
    { id: 'basic', label: t('scheduler.tab_basic'), icon: Settings, show: true },
    { id: 'schedule', label: t('scheduler.tab_schedule'), icon: Calendar, show: true },
    { id: 'conditions', label: t('scheduler.tab_conditions'), icon: Filter, show: true },
    { id: 'execution', label: t('scheduler.tab_execution'), icon: ShieldCheck, show: true },
    { id: 'targets', label: t('scheduler.tab_targets'), icon: Server, show: isAdminMode },
    { id: 'tasks', label: t('scheduler.tab_tasks'), icon: ListOrdered, show: true },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        className="card-puffy relative flex max-h-[92vh] w-full max-w-5xl flex-col p-6"
      >
        <button
          onClick={onClose}
          className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"
        >
          <X size={18} />
        </button>
        <h2 className="mb-3 text-xl font-black text-gray-800 dark:text-white">
          {profile ? t('scheduler.edit_profile') : t('scheduler.create_profile')}
        </h2>

        <div className="mb-3 flex flex-wrap gap-2 border-b border-pastel-blue/20 pb-3 dark:border-dream-border">
          {tabs
            .filter((tabDef) => tabDef.show)
            .map((tabDef) => (
              <button
                key={tabDef.id}
                type="button"
                onClick={() => setTab(tabDef.id)}
                className={`rounded-2xl px-3 py-1.5 text-xs font-black transition ${
                  tab === tabDef.id ? TAB_ACTIVE : TAB_IDLE
                }`}
              >
                <tabDef.icon size={12} className="mr-1 inline" /> {tabDef.label}
              </button>
            ))}
        </div>

        <form
          onSubmit={submit}
          className="grid flex-1 gap-3 overflow-y-auto pr-2 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]"
        >
          <div className="min-w-0 space-y-3">
            {tab === 'basic' && (
              <div className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-bold text-gray-500">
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
                onChange={(next) => update({ tasks: next })}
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

          <div className="lg:col-span-2 mt-2 flex gap-3">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 rounded-2xl border-2 border-gray-200 py-3 font-bold text-gray-500 transition hover:bg-gray-50"
            >
              {t('common.cancel')}
            </button>
            <button type="submit" className="btn-puffy flex-1 py-3 font-bold text-gray-700">
              <Save size={16} className="mr-2 inline" />
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}

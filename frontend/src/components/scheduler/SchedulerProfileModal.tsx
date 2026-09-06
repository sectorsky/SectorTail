/**
 * SchedulerProfileModal — 複合条件スケジューラ対応版。
 *
 * タブ構成: basic / schedule / conditions / execution / targets / tasks
 * 自然文プレビュー + 次回実行予定は SchedulerPreviewPanel が常時表示する。
 *
 * UI 部 (本ファイル) はタブ表示と各サブコンポーネントへの委譲に専念し、
 * state ロジックは useSchedulerProfileForm.ts、各タブは別ファイルに分割している。
 *
 * [既存修正]
 *  ・ExecutionControlEditor に servers と isAdminMode を渡し、サーバー単位
 *    スケジューラでは「対象サーバータグ / 除外サーバータグ」が非表示になる
 *    ようにする。
 *  ・SchedulerPreviewPanel にも isAdminMode を渡し、describeExecution が
 *    サーバー単位時に include/exclude tags の自然文出力を抑制できるようにする。
 *
 * [第1回タスクタブ拡張]
 *  ・SchedulerTaskList に taskDefs / taskCategories / taskMeta を渡す。
 *
 * [第3回タスクタブ拡張]
 *  ・SchedulerTaskList に credentials / schedulerProfiles / discordTemplates を
 *    渡し、Discord送信タスクとスケジュール制御タスクの動的フォームが
 *    必要なデータを参照できるようにする。
 *
 * [今回修正 — 入力中の空値許容 + 保存時必須チェック]
 *  ・時刻タブ / 条件タブ / 実行制御タブ / タスクタブの数値欄を、各サブ
 *    コンポーネント側で NumberDraftInput (= useNumberDraft 共通フック) に
 *    統一した。入力中の空欄は一時的に保持され、親 state には反映されない。
 *  ・本ファイルでは「保存 (submit) 時にだけ必須チェックを実行する」方針を
 *    維持しつつ、タスクタブの必須項目チェックも追加する:
 *      - 各タスクの task_type が空のままなら未選択エラー
 *      - 各タスクの可視 (show_when 満たす) かつ required フィールドが
 *        空 / undefined / '' / 配列なら length=0 なら未入力エラー
 *      - エラー時は tasks タブへ自動切替し、対象タスクが何番目かを toast で
 *        知らせる (= 入力漏れの場所が分かる)
 *    これにより「入力中は空値を許容し、保存時にだけチェックする」要件を
 *    全タブで満たす。
 *  ・既存の interval_seconds / run_at 必須チェックはそのまま維持。
 */
'use client'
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
 * 「未入力」判定ヘルパー。
 * 空文字 / null / undefined / 空配列 を未入力とみなす。
 * 数値 0 や false は未入力扱いにしない (= 明示的にユーザーが設定し得る値)。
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
   * [今回修正] 保存時の必須チェック (全タブ横断版)。
   *
   *  ・時刻タブ: interval_seconds は kind === 'interval' のときのみ必須、
   *    run_at は kind === 'once' のときのみ必須。
   *  ・タスクタブ: 各タスクについて
   *      - task_type が未選択 → エラー
   *      - show_when を満たす required フィールドが未入力 → エラー
   *    入力中は useNumberDraft 等で空値を保持できるが、最終 submit では
   *    ここで確実にチェックする。
   *  ・条件タブ / 実行制御タブ: 数値欄は「0 = 制限なし / 無制限」の意味で
   *    使われているため、空値を 0 と等価に扱ってよい。required 項目は無いため
   *    特段の追加チェックは不要 (= 空のままでも保存可能)。
   *
   * 不備があれば該当タブへ自動で切り替えてエラーメッセージを toast 表示し、
   * 保存処理を中断する。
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

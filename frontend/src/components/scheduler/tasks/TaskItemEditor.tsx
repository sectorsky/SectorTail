/**
 * スケジューラ「タスク」タブ拡張 — 単一タスク行エディター。
 *
 * 構成:
 *  ┌─ 並び順 / 削除 操作 ─┐
 *  │  [分類プルダウン] → [タスク種別プルダウン]                   │
 *  │  [動的フォーム (TaskDynamicForm)]                            │
 *  │  [共通メタ (TaskCommonMetaEditor)]                            │
 *
 * - 分類未選択時はタスク一覧プルダウンを disabled
 * - 分類変更時に taskType をリセット (params もスキーマに合わせて再構築)
 * - タスク未選択時はフォーム非表示 (= プレースホルダー)
 * - 危険度バッジ表示 (danger / caution)
 * - サーバー単位画面 (context=server) ではサーバー選択フィールドを隠す
 *
 * [第3回追加]
 *  - credentials / schedulerProfiles / discordTemplates を TaskDynamicForm に伝搬
 *  - onParamsReplace を提供 (テンプレ適用で複数 params をまとめて差し替える)
 */
'use client'
import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  applyTaskTypeChange,
  categoryOfTask,
  findCategoryDef,
  findTaskDefinition,
  tasksByCategory,
  visibleFields,
} from '@/lib/scheduler/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  SchedulerProfileLite,
  SchedulerTaskItem,
  TaskCategoryDef,
  TaskContext,
  TaskDefinition,
} from '@/lib/scheduler/taskTypes'
import TaskCommonMetaEditor from './TaskCommonMetaEditor'
import TaskDynamicForm from './TaskDynamicForm'

interface Props {
  task: SchedulerTaskItem
  index: number
  total: number
  context: TaskContext
  categories: TaskCategoryDef[]
  taskDefs: TaskDefinition[]
  servers: any[]
  backupProfiles: any[]
  /** [第3回] Discord 資格情報セット (全体 + サーバー専用 マージ済み) */
  credentials: DiscordCredentialSetSafe[]
  /** [第3回] スケジューラープロファイル一覧 */
  schedulerProfiles: SchedulerProfileLite[]
  /** [第3回] Discord テンプレート定義 */
  discordTemplates: DiscordTemplateDef[]
  onChange: (patch: Partial<SchedulerTaskItem>) => void
  onMove: (dir: -1 | 1) => void
  onRemove: () => void
  onReplaceTaskType: (next: SchedulerTaskItem) => void
}

const SELECT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-white'
const ICON_BTN =
  'flex h-9 w-9 items-center justify-center rounded-2xl text-gray-500 transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 disabled:opacity-30 dark:text-gray-300 dark:hover:bg-dream-bg'

export default function TaskItemEditor({
  task,
  index,
  total,
  context,
  categories,
  taskDefs,
  servers,
  backupProfiles,
  credentials,
  schedulerProfiles,
  discordTemplates,
  onChange,
  onMove,
  onRemove,
  onReplaceTaskType,
}: Props) {
  const { t } = useI18n()
  const currentCategory = categoryOfTask(taskDefs, task.task_type)
  const def = findTaskDefinition(taskDefs, task.task_type)
  const categoryDef = findCategoryDef(categories, currentCategory)
  const tasksForCat = currentCategory
    ? tasksByCategory(taskDefs, currentCategory, context)
    : []
  const fields = def ? visibleFields(def.schema, context) : []

  const dangerBadge = def
    ? def.danger === 'danger'
      ? {
          label: t('scheduler.task_danger.danger'),
          cls: 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-200',
        }
      : def.danger === 'caution'
        ? {
            label: t('scheduler.task_danger.caution'),
            cls: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-200',
          }
        : null
    : null

  return (
    <div
      className={`flex items-start gap-2 rounded-2xl bg-gradient-to-br from-pastel-blue/15 via-white to-pastel-pink/15 p-3 dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg ${
        task.enabled ? '' : 'opacity-60'
      }`}
    >
      <div className="flex flex-col gap-1">
        <button
          type="button"
          onClick={() => onMove(-1)}
          disabled={index === 0}
          className={ICON_BTN}
          aria-label={t('scheduler.task_move_up')}
        >
          <ArrowUp size={14} />
        </button>
        <button
          type="button"
          onClick={() => onMove(1)}
          disabled={index === total - 1}
          className={ICON_BTN}
          aria-label={t('scheduler.task_move_down')}
        >
          <ArrowDown size={14} />
        </button>
      </div>

      <div className="min-w-0 flex-1 space-y-3">
        {/* 分類 → タスク種別 の二段プルダウン */}
        <div className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2">
          <div className="min-w-0">
            <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('scheduler.task_category')}
              <Tooltip text={t('scheduler.task_category_tip')} />
            </label>
            <select
              value={currentCategory}
              onChange={(e) => {
                const next = e.target.value
                // 分類変更時にタスク選択をリセット (params も初期化)
                const reset: SchedulerTaskItem = {
                  ...task,
                  task_type: '',
                  params: task.server_id ? { server_id: task.server_id } : {},
                }
                onReplaceTaskType(reset)
                void next
              }}
              className={SELECT_CLS}
            >
              <option value="">{t('scheduler.task_category_select')}</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>{t(c.label_key)}</option>
              ))}
            </select>
          </div>

          <div className="min-w-0">
            <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('scheduler.task_type_field')}
              <Tooltip text={t('scheduler.task_type_field_tip')} />
            </label>
            <select
              value={task.task_type}
              onChange={(e) => {
                const next = applyTaskTypeChange(task, e.target.value, taskDefs)
                onReplaceTaskType(next)
              }}
              disabled={!currentCategory && !task.task_type}
              className={SELECT_CLS}
            >
              <option value="">
                {currentCategory
                  ? t('scheduler.task_type_select')
                  : t('scheduler.task_type_select_after_category')}
              </option>
              {tasksForCat.map((d) => (
                <option
                  key={d.task_type}
                  value={d.task_type}
                  disabled={!d.implemented}
                >
                  {t(d.label_key)}
                  {!d.implemented ? ` (${t('scheduler.task_pending_suffix')})` : ''}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* 説明 + 危険度バッジ */}
        {def && (
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            {dangerBadge && (
              <span className={`rounded-full px-2 py-0.5 font-bold ${dangerBadge.cls}`}>
                {dangerBadge.label}
              </span>
            )}
            <span className="text-gray-500 dark:text-gray-400">
              {t(def.description_key)}
            </span>
            {categoryDef && (
              <span className="text-gray-400">/ {t(categoryDef.label_key)}</span>
            )}
          </div>
        )}

        {/* 動的フォーム (タスク未選択ならプレースホルダー) */}
        {task.task_type && def ? (
          <TaskDynamicForm
            task={task}
            definition={def}
            fields={fields}
            servers={servers}
            backupProfiles={backupProfiles}
            credentials={credentials}
            schedulerProfiles={schedulerProfiles}
            discordTemplates={discordTemplates}
            onParamChange={(key, value) =>
              onChange({ params: { ...task.params, [key]: value } })
            }
            onParamsReplace={(nextParams) => onChange({ params: nextParams })}
            onServerIdChange={(value) =>
              onChange({
                server_id: value || null,
                params: { ...task.params, server_id: value || undefined },
              })
            }
          />
        ) : (
          <p className="rounded-2xl border-2 border-dashed border-pastel-blue/30 px-3 py-3 text-xs text-gray-400 dark:border-dream-border">
            {currentCategory
              ? t('scheduler.task_form_placeholder_select_task')
              : t('scheduler.task_form_placeholder_select_category')}
          </p>
        )}

        {/* 共通メタ */}
        <TaskCommonMetaEditor task={task} onChange={onChange} />
      </div>

      <button
        type="button"
        onClick={onRemove}
        className="rounded-2xl px-2 py-1 text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10"
        aria-label={t('common.delete')}
      >
        <Trash2 size={16} />
      </button>
    </div>
  )
}

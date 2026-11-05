'use client'

/**
 * EN: Single scheduler task item editor combining category selection, dynamic forms, and common metadata.
 * JA: カテゴリ選択、動的パラメータフォーム、および共通メタ設定を統合したタスクエディター。
 */

import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'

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
  /**
   * EN: Registered Discord credential sets.
   * JA: 登録済み Discord 資格情報セット一覧。
   */
  credentials: DiscordCredentialSetSafe[]
  /**
   * EN: Available scheduler profiles.
   * JA: 利用可能なスケジューラープロファイル一覧。
   */
  schedulerProfiles: SchedulerProfileLite[]
  /**
   * EN: Predefined Discord message templates.
   * JA: 定型 Discord メッセージテンプレート定義一覧。
   */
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

  // task_type から派生したカテゴリ (タスク選択済みのときは必ずこの値が正)
  const derivedCategory = categoryOfTask(taskDefs, task.task_type)

  // 「ユーザーがプルダウンで選択した分類」を独立して保持する。
  // task_type が空 (= まだタスク種別を選んでいない) 状態でも分類値が
  // 安定して保持されるようにするのが目的。
  const [selectedCategory, setSelectedCategory] = useState<string>(derivedCategory)

  // 外部から task が差し替わった / task_type が変わった場合に追従する。
  // - 編集モードで既存タスクを開いたとき
  // - applyTaskTypeChange によって新しい task_type が反映されたとき
  // - 削除 / 並び替えで別 task の props が渡ってきたとき
  useEffect(() => {
    if (derivedCategory) {
      // task_type が解決できているなら、表示中の分類もそれに揃える
      if (selectedCategory !== derivedCategory) {
        setSelectedCategory(derivedCategory)
      }
      return
    }
    // task_type が空 (新規追加直後 or リセット直後) のときは現状維持。
    // ただし taskDefs ロード前の初期描画で selectedCategory が空のまま
    // になることがあるので、その状態は許容する (ユーザーが選ぶまで空)。
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [derivedCategory, task.task_type])

  // 表示・候補抽出に使う「現在の分類」。
  // task_type が選ばれていればそちらを優先 (定義との整合を保つ)、
  // 未選択なら手動で選ばれた分類を採用する。
  const currentCategory = derivedCategory || selectedCategory

  const def = findTaskDefinition(taskDefs, task.task_type)
  const categoryDef = findCategoryDef(categories, currentCategory)

  // 当該分類 × 現在の context (server / global) で利用可能なタスク定義のみ
  const tasksForCat = useMemo(
    () => (currentCategory ? tasksByCategory(taskDefs, currentCategory, context) : []),
    [currentCategory, taskDefs, context],
  )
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

  // タスク種別プルダウンの非活性条件:
  //   - 分類がまだ選ばれていない場合のみ disabled
  //   - 分類が選ばれていれば、候補が 0 件でも (空状態の説明を出すために)
  //     プルダウン自体は活性のままにする (ただし選択肢は無い)
  const taskSelectDisabled = !currentCategory

  // タスク種別の placeholder ラベル
  const taskTypePlaceholder = !currentCategory
    ? t('scheduler.task_type_select_after_category')
    : tasksForCat.length === 0
      ? t('scheduler.task_no_tasks_in_category')
      : t('scheduler.task_type_select')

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
                // 1) まず手動選択中の分類値を更新する (これがあるから空 task でも
                //    タスク種別プルダウンが活性化される)
                setSelectedCategory(next)
                // 2) 分類変更により、既存の task_type は無効になり得るので
                //    task_type と params を初期化する。server_id だけは引き継ぐ。
                if (task.task_type) {
                  const reset: SchedulerTaskItem = {
                    ...task,
                    task_type: '',
                    params: task.server_id ? { server_id: task.server_id } : {},
                  }
                  onReplaceTaskType(reset)
                }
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
              disabled={taskSelectDisabled}
              className={SELECT_CLS}
            >
              <option value="">{taskTypePlaceholder}</option>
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
            {/* 分類選択済みだが候補が 0 件のときの補助文言 */}
            {currentCategory && tasksForCat.length === 0 && (
              <p className="mt-1 text-[11px] text-gray-400 dark:text-gray-500">
                {t('scheduler.task_no_tasks_in_category_hint')}
              </p>
            )}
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

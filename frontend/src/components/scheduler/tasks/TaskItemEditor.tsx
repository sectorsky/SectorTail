'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Single scheduler task item editor combining category selection, dynamic forms, and common metadata.
 * JA: カテゴリ選択、動的パラメータフォーム、および共通メタ設定を統合したタスクエディター。
 */

import { ArrowDown, ArrowUp, ChevronDown, ChevronRight, SlidersHorizontal, Trash2 } from 'lucide-react'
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
  credentials: DiscordCredentialSetSafe[]
  schedulerProfiles: SchedulerProfileLite[]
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
  task, index, total, context, categories, taskDefs, servers, backupProfiles,
  credentials, schedulerProfiles, discordTemplates, onChange, onMove, onRemove, onReplaceTaskType,
}: Props) {
  const { t } = useI18n()
  const derivedCategory = categoryOfTask(taskDefs, task.task_type)
  // EN: Track manually chosen category independently when task_type is empty.
  // JA: task_type 未選択時でもプルダウン上の選択カテゴリを安定保持する。
  const [selectedCategory, setSelectedCategory] = useState<string>(derivedCategory)
  const [showMeta, setShowMeta] = useState<boolean>(
    () => Boolean(
      (task.retry_count ?? 0) > 0 || (task.timeout_seconds ?? 0) > 0 ||
      task.continue_on_failure || task.label || !task.enabled,
    ),
  )

  useEffect(() => {
    if (derivedCategory && selectedCategory !== derivedCategory) {
      setSelectedCategory(derivedCategory)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [derivedCategory, task.task_type])

  const currentCategory = derivedCategory || selectedCategory
  const def = findTaskDefinition(taskDefs, task.task_type)
  const categoryDef = findCategoryDef(categories, currentCategory)
  const tasksForCat = useMemo(
    () => (currentCategory ? tasksByCategory(taskDefs, currentCategory, context) : []),
    [currentCategory, taskDefs, context],
  )
  const fields = def ? visibleFields(def.schema, context) : []

  const dangerBadge = def
    ? def.danger === 'danger'
      ? { label: t('scheduler.task_danger.danger'), cls: 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-200' }
      : def.danger === 'caution'
        ? { label: t('scheduler.task_danger.caution'), cls: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-200' }
        : null
    : null

  const taskSelectDisabled = !currentCategory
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
        <button type="button" onClick={() => onMove(-1)} disabled={index === 0} className={ICON_BTN} aria-label={t('scheduler.task_move_up')}>
          <ArrowUp size={14} />
        </button>
        <button type="button" onClick={() => onMove(1)} disabled={index === total - 1} className={ICON_BTN} aria-label={t('scheduler.task_move_down')}>
          <ArrowDown size={14} />
        </button>
      </div>

      <div className="min-w-0 flex-1 space-y-3">
        <div className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2">
          <div className="min-w-0">
            <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('scheduler.task_category')}
              <Tooltip text={t('scheduler.task_category_tip')} />
            </label>
            <select
              value={currentCategory}
              onChange={(e) => {
                setSelectedCategory(e.target.value)
                if (task.task_type) {
                  onReplaceTaskType({
                    ...task,
                    task_type: '',
                    params: task.server_id ? { server_id: task.server_id } : {},
                  })
                }
              }}
              className={SELECT_CLS}
            >
              <option value="">{t('scheduler.task_category_select')}</option>
              {categories.map((c) => <option key={c.id} value={c.id}>{t(c.label_key)}</option>)}
            </select>
          </div>

          <div className="min-w-0">
            <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
              {t('scheduler.task_type_field')}
              <Tooltip text={t('scheduler.task_type_field_tip')} />
            </label>
            <select
              value={task.task_type}
              onChange={(e) => onReplaceTaskType(applyTaskTypeChange(task, e.target.value, taskDefs))}
              disabled={taskSelectDisabled}
              className={SELECT_CLS}
            >
              <option value="">{taskTypePlaceholder}</option>
              {tasksForCat.map((d) => (
                <option key={d.task_type} value={d.task_type} disabled={!d.implemented}>
                  {t(d.label_key)}{!d.implemented ? ` (${t('scheduler.task_pending_suffix')})` : ''}
                </option>
              ))}
            </select>
            {currentCategory && tasksForCat.length === 0 && (
              <p className="mt-1 text-[11px] text-gray-400 dark:text-gray-500">
                {t('scheduler.task_no_tasks_in_category_hint')}
              </p>
            )}
          </div>
        </div>

        {def && (
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            {dangerBadge && <span className={`rounded-full px-2 py-0.5 font-bold ${dangerBadge.cls}`}>{dangerBadge.label}</span>}
            <span className="text-gray-500 dark:text-gray-400">{t(def.description_key)}</span>
            {categoryDef && <span className="text-gray-400 dark:text-gray-500">/ {t(categoryDef.label_key)}</span>}
          </div>
        )}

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
            onParamChange={(key, value) => onChange({ params: { ...task.params, [key]: value } })}
            onParamsReplace={(nextParams) => onChange({ params: nextParams })}
            onServerIdChange={(value) =>
              onChange({ server_id: value || null, params: { ...task.params, server_id: value || undefined } })
            }
          />
        ) : (
          <p className="rounded-2xl border-2 border-dashed border-pastel-blue/30 px-3 py-3 text-xs text-gray-400 dark:border-dream-border dark:text-gray-500">
            {currentCategory ? t('scheduler.task_form_placeholder_select_task') : t('scheduler.task_form_placeholder_select_category')}
          </p>
        )}

        <div className="rounded-xl border border-pastel-blue/25 dark:border-dream-border bg-white/50 dark:bg-dream-bg/40 overflow-hidden">
          <button
            type="button"
            onClick={() => setShowMeta((v) => !v)}
            className="w-full px-3 py-2 flex items-center justify-between text-[11px] font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 transition-colors"
          >
            <span className="flex items-center gap-1.5">
              <SlidersHorizontal size={12} />
              <span>{t('scheduler.advanced_task_meta_toggle')}</span>
            </span>
            {showMeta ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
          {showMeta && (
            <div className="p-2.5 border-t border-pastel-blue/20 dark:border-dream-border">
              <TaskCommonMetaEditor task={task} onChange={onChange} />
            </div>
          )}
        </div>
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

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Full-width collapsible automation task card with compact top header, summary badge, dynamic form, and common metadata.
 * JA: 上部コンパクトヘッダー・1 行要約・折りたたみ開閉を備えた全幅オートメーションタスクカードエディター。
 */

import {
  ArrowDown, ArrowUp, ChevronDown, ChevronRight, SlidersHorizontal, Trash2,
} from 'lucide-react'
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
} from '@/lib/automation/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  AutomationProfileLite,
  AutomationTaskItem,
  TaskCategoryDef,
  TaskContext,
  TaskDefinition,
} from '@/lib/automation/taskTypes'
import { summarizeAutomationTask } from '@/lib/automationUi'

import TaskCommonMetaEditor from './TaskCommonMetaEditor'
import TaskDynamicForm from './TaskDynamicForm'

interface Props {
  task: AutomationTaskItem
  index: number
  total: number
  collapsed?: boolean
  context: TaskContext
  categories: TaskCategoryDef[]
  taskDefs: TaskDefinition[]
  servers: any[]
  backupProfiles: any[]
  credentials: DiscordCredentialSetSafe[]
  automationProfiles: AutomationProfileLite[]
  discordTemplates: DiscordTemplateDef[]
  onToggleCollapse?: () => void
  onChange: (patch: Partial<AutomationTaskItem>) => void
  onMove: (dir: -1 | 1) => void
  onRemove: () => void
  onReplaceTaskType: (next: AutomationTaskItem) => void
}

const SELECT_CLS =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-white'
const ICON_BTN =
  'flex h-7 w-7 items-center justify-center rounded-xl text-gray-500 transition hover:bg-pastel-blue/20 disabled:opacity-30 dark:text-gray-300 dark:hover:bg-dream-bg'

export default function TaskItemEditor({
  task,
  index,
  total,
  collapsed = false,
  context,
  categories,
  taskDefs,
  servers,
  backupProfiles,
  credentials,
  automationProfiles,
  discordTemplates,
  onToggleCollapse,
  onChange,
  onMove,
  onRemove,
  onReplaceTaskType,
}: Props) {
  const { t } = useI18n()
  const derivedCategory = categoryOfTask(taskDefs, task.task_type)
  // EN: Track manually chosen category independently when task_type is empty.
  // JA: task_type 未選択時でもプルダウン上の選択カテゴリを安定保持する。
  const [selectedCategory, setSelectedCategory] = useState<string>(derivedCategory)
  const [showMeta, setShowMeta] = useState<boolean>(() => Boolean(
    (task.retry_count ?? 0) > 0 || (task.timeout_seconds ?? 0) > 0 || task.continue_on_failure || task.label || !task.enabled,
  ))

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

  const summary = useMemo(
    () => summarizeAutomationTask(t, task, { servers, backupProfiles }),
    [t, task, servers, backupProfiles],
  )

  const dangerBadge = def
    ? def.danger === 'danger'
      ? { label: t('automation.task_danger.danger'), cls: 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-200' }
      : def.danger === 'caution'
        ? { label: t('automation.task_danger.caution'), cls: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-200' }
        : null
    : null

  const taskSelectDisabled = !currentCategory
  const taskTypePlaceholder = !currentCategory
    ? t('automation.task_type_select_after_category')
    : tasksForCat.length === 0
      ? t('automation.task_no_tasks_in_category')
      : t('automation.task_type_select')

  return (
    <div
      className={`overflow-hidden rounded-2xl border border-pastel-blue/35 bg-gradient-to-br from-pastel-blue/15 via-white to-pastel-pink/15 shadow-sm dark:border-dream-border dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg ${
        task.enabled ? '' : 'opacity-65'
      }`}
    >
      {/* EN: Compact top header frees horizontal width previously consumed by side move/delete rails.
          JA: 左右に常設していた移動・削除列を上部ヘッダーへ統合し、フォーム本体がカード全幅を使えるようにする。 */}
      <div className="flex items-center justify-between gap-2 px-2.5 py-2 sm:px-3">
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-expanded={!collapsed}
          className="flex min-w-0 flex-1 items-center gap-2 text-left"
        >
          <span className="shrink-0 text-gray-500 dark:text-gray-300">
            {collapsed ? <ChevronRight size={15} /> : <ChevronDown size={15} />}
          </span>
          <span className="shrink-0 rounded-lg bg-pastel-blue/30 px-1.5 py-0.5 font-mono text-[10.5px] font-black text-gray-800 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
            #{index + 1}
          </span>
          <span className="min-w-0 flex-1 truncate text-xs font-black text-gray-800 dark:text-white">
            {summary.typeLabel}
            {summary.detail && (
              <span className="ml-1.5 font-normal text-gray-500 dark:text-gray-300">
                — {summary.detail}
              </span>
            )}
          </span>
          {dangerBadge && (
            <span className={`hidden shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold sm:inline-flex ${dangerBadge.cls}`}>
              {dangerBadge.label}
            </span>
          )}
          {!task.enabled && (
            <span className="shrink-0 rounded-full bg-gray-200/80 px-2 py-0.5 text-[10px] font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
              {t('automation.disabled')}
            </span>
          )}
        </button>

        <div className="flex shrink-0 items-center gap-0.5">
          <button type="button" onClick={() => onMove(-1)} disabled={index === 0} className={ICON_BTN} aria-label={t('automation.task_move_up')}>
            <ArrowUp size={13} />
          </button>
          <button type="button" onClick={() => onMove(1)} disabled={index === total - 1} className={ICON_BTN} aria-label={t('automation.task_move_down')}>
            <ArrowDown size={13} />
          </button>
          <button type="button" onClick={onRemove} className="flex h-7 w-7 items-center justify-center rounded-xl text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10" aria-label={t('common.delete')}>
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      {!collapsed && (
        <div className="space-y-3 border-t border-pastel-blue/25 px-2.5 py-3 sm:px-3.5 dark:border-dream-border">
          <div className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2">
            <div className="min-w-0">
              <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
                {t('automation.task_category')}
                <Tooltip text={t('automation.task_category_tip')} />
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
                <option value="">{t('automation.task_category_select')}</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{t(c.label_key)}</option>
                ))}
              </select>
            </div>

            <div className="min-w-0">
              <label className="mb-1 flex items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
                {t('automation.task_type_field')}
                <Tooltip text={t('automation.task_type_field_tip')} />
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
                    {t(d.label_key)}{!d.implemented ? ` (${t('automation.task_pending_suffix')})` : ''}
                  </option>
                ))}
              </select>
              {currentCategory && tasksForCat.length === 0 && (
                <p className="mt-1 text-[11px] text-gray-400 dark:text-gray-500">
                  {t('automation.task_no_tasks_in_category_hint')}
                </p>
              )}
            </div>
          </div>

          {def && (
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              {dangerBadge && <span className={`rounded-full px-2 py-0.5 font-bold sm:hidden ${dangerBadge.cls}`}>{dangerBadge.label}</span>}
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
              automationProfiles={automationProfiles}
              discordTemplates={discordTemplates}
              onParamChange={(key, value) => onChange({ params: { ...task.params, [key]: value } })}
              onParamsReplace={(nextParams) => onChange({ params: nextParams })}
              onServerIdChange={(value) =>
                onChange({ server_id: value || null, params: { ...task.params, server_id: value || undefined } })
              }
            />
          ) : (
            <p className="rounded-2xl border-2 border-dashed border-pastel-blue/30 px-3 py-3 text-xs text-gray-400 dark:border-dream-border dark:text-gray-500">
              {currentCategory ? t('automation.task_form_placeholder_select_task') : t('automation.task_form_placeholder_select_category')}
            </p>
          )}

          <div className="overflow-hidden rounded-xl border border-pastel-blue/25 bg-white/50 dark:border-dream-border dark:bg-dream-bg/40">
            <button
              type="button"
              onClick={() => setShowMeta((v) => !v)}
              className="flex w-full items-center justify-between px-3 py-2 text-[11px] font-bold text-gray-600 transition-colors hover:bg-pastel-blue/10 dark:text-gray-300"
            >
              <span className="flex items-center gap-1.5">
                <SlidersHorizontal size={12} />
                <span>{t('automation.advanced_task_meta_toggle')}</span>
              </span>
              {showMeta ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            </button>
            {showMeta && (
              <div className="border-t border-pastel-blue/20 p-2.5 dark:border-dream-border">
                <TaskCommonMetaEditor task={task} onChange={onChange} />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

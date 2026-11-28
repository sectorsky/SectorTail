'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Scheduler task list editor coordinating task reordering, dynamic parameter forms, and actions.
 * JA: タスクの順序入れ替え、動的パラメータ設定、および追加・削除を管理するタスクリストエディター。
 */

import { Plus } from 'lucide-react'
import { useMemo } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  FALLBACK_TASK_META,
  newSchedulerTask,
} from '@/lib/scheduler/taskDefinitions'
import { FALLBACK_DISCORD_TEMPLATES } from '@/lib/scheduler/discordTemplates'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  SchedulerProfileLite,
  SchedulerTaskItem,
  TaskCategoryDef,
  TaskCommonMetaDefaults,
  TaskContext,
  TaskDefinition,
} from '@/lib/scheduler/taskTypes'

import TaskItemEditor from './tasks/TaskItemEditor'

interface Props {
  tasks: SchedulerTaskItem[]
  servers: any[]
  backupProfiles: any[]
  serverId?: string
  /**
   * EN: Available task definitions from scheduler metadata.
   * JA: スケジューラ定義から取得された利用可能なタスク定義一覧。
   */
  taskDefs: TaskDefinition[]
  /**
   * EN: Category classifications for grouping task types.
   * JA: タスク種別を分類するカテゴリ定義一覧。
   */
  taskCategories: TaskCategoryDef[]
  /**
   * EN: Default metadata values for new tasks.
   * JA: 新規タスク用の共通メタ初期値。
   */
  taskMeta?: TaskCommonMetaDefaults
  /**
   * EN: Registered Discord credential sets for notification tasks.
   * JA: 通知タスク用の登録済み Discord 資格情報セット一覧。
   */
  credentials?: DiscordCredentialSetSafe[]
  /**
   * EN: Available scheduler profiles for profile invocation tasks.
   * JA: プロファイル連携タスク用の利用可能なスケジューラープロファイル一覧。
   */
  schedulerProfiles?: SchedulerProfileLite[]
  /**
   * EN: Predefined Discord message templates.
   * JA: 定型 Discord メッセージテンプレート定義一覧。
   */
  discordTemplates?: DiscordTemplateDef[]
  onChange: (next: SchedulerTaskItem[]) => void
}

export default function SchedulerTaskList({
  tasks,
  servers,
  backupProfiles,
  serverId,
  taskDefs,
  taskCategories,
  taskMeta,
  credentials,
  schedulerProfiles,
  discordTemplates,
  onChange,
}: Props) {
  const { t } = useI18n()
  const context: TaskContext = serverId ? 'server' : 'global'
  const meta = taskMeta ?? FALLBACK_TASK_META
  const creds = credentials ?? []
  const profiles = schedulerProfiles ?? []
  const templates = discordTemplates && discordTemplates.length
    ? discordTemplates
    : FALLBACK_DISCORD_TEMPLATES

  const update = (idx: number, patch: Partial<SchedulerTaskItem>) =>
    onChange(tasks.map((task, i) => (i === idx ? { ...task, ...patch } : task)))
  const replace = (idx: number, next: SchedulerTaskItem) =>
    onChange(tasks.map((task, i) => (i === idx ? next : task)))
  const remove = (idx: number) => onChange(tasks.filter((_, i) => i !== idx))
  const move = (idx: number, dir: -1 | 1) => {
    const target = idx + dir
    if (target < 0 || target >= tasks.length) return
    const next = tasks.slice()
    ;[next[idx], next[target]] = [next[target], next[idx]]
    onChange(next)
  }
  const add = () => {
    onChange([
      ...tasks,
      newSchedulerTask('', meta, taskDefs, { serverId: serverId ?? null }),
    ])
  }

  const showEmptyHint = useMemo(() => tasks.length === 0, [tasks.length])
  const hasDefs = taskDefs.length > 0

  return (
    <div className="space-y-2">
      {!hasDefs && (
        <p className="rounded-2xl bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
          {t('scheduler.task_defs_loading')}
        </p>
      )}

      {tasks.map((task, idx) => (
        <TaskItemEditor
          key={task.uid ?? `task-${idx}`}
          task={task}
          index={idx}
          total={tasks.length}
          context={context}
          categories={taskCategories}
          taskDefs={taskDefs}
          servers={servers}
          backupProfiles={backupProfiles}
          credentials={creds}
          schedulerProfiles={profiles}
          discordTemplates={templates}
          onChange={(patch) => update(idx, patch)}
          onMove={(dir) => move(idx, dir)}
          onRemove={() => remove(idx)}
          onReplaceTaskType={(next) => replace(idx, next)}
        />
      ))}

      {showEmptyHint && (
        <div className="flex items-center justify-center gap-1 rounded-2xl border-2 border-dashed border-pastel-blue/30 px-4 py-6 text-center text-xs text-gray-400 dark:border-dream-border">
          <span>{t('scheduler.no_tasks')}</span>
          <Tooltip text={t('scheduler.no_tasks_tip')} />
        </div>
      )}

      <button
        type="button"
        onClick={add}
        disabled={!hasDefs}
        className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-pastel-blue/50 bg-pastel-blue/35 px-4 py-2 text-xs font-black text-gray-800 shadow-btn transition hover:-translate-y-0.5 hover:bg-pastel-blue/50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white dark:hover:bg-dream-border/60"
      >
        <Plus size={14} /> {t('scheduler.add_task')}
      </button>
    </div>
  )
}

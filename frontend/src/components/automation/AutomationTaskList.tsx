'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation task list editor with collapsible multi-task accordions, expand/collapse all controls, and reordering.
 * JA: 複数タスクの折りたたみ・一括開閉・順序入れ替えに対応したオートメーションタスクリストエディター。
 */

import { ChevronsDownUp, ChevronsUpDown, Plus } from 'lucide-react'
import { useMemo, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  FALLBACK_TASK_META,
  newAutomationTask,
} from '@/lib/automation/taskDefinitions'
import { FALLBACK_DISCORD_TEMPLATES } from '@/lib/automation/discordTemplates'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  AutomationProfileLite,
  AutomationTaskItem,
  TaskCategoryDef,
  TaskCommonMetaDefaults,
  TaskContext,
  TaskDefinition,
} from '@/lib/automation/taskTypes'

import TaskItemEditor from './tasks/TaskItemEditor'

interface Props {
  tasks: AutomationTaskItem[]
  servers: any[]
  backupProfiles: any[]
  serverId?: string
  taskDefs: TaskDefinition[]
  taskCategories: TaskCategoryDef[]
  taskMeta?: TaskCommonMetaDefaults
  credentials?: DiscordCredentialSetSafe[]
  automationProfiles?: AutomationProfileLite[]
  discordTemplates?: DiscordTemplateDef[]
  onChange: (next: AutomationTaskItem[]) => void
}

function taskKeyOf(task: AutomationTaskItem, idx: number): string {
  return task.uid ?? `task-${idx}`
}

export default function AutomationTaskList({
  tasks,
  servers,
  backupProfiles,
  serverId,
  taskDefs,
  taskCategories,
  taskMeta,
  credentials,
  automationProfiles,
  discordTemplates,
  onChange,
}: Props) {
  const { t } = useI18n()
  const context: TaskContext = serverId ? 'server' : 'global'
  const meta = taskMeta ?? FALLBACK_TASK_META
  const creds = credentials ?? []
  const profiles = automationProfiles ?? []
  const templates = discordTemplates && discordTemplates.length
    ? discordTemplates
    : FALLBACK_DISCORD_TEMPLATES

  // EN: Default to first task expanded and subsequent tasks collapsed when editing multi-task profiles.
  // JA: 複数タスク時は先頭のみ展開し、2 件目以降は折りたたんだ状態で開始して視認性を保つ。
  const [collapsedMap, setCollapsedMap] = useState<Record<string, boolean>>(() => {
    const initial: Record<string, boolean> = {}
    if (tasks.length > 1) {
      tasks.forEach((task, idx) => {
        initial[taskKeyOf(task, idx)] = idx > 0
      })
    }
    return initial
  })

  const update = (idx: number, patch: Partial<AutomationTaskItem>) =>
    onChange(tasks.map((task, i) => (i === idx ? { ...task, ...patch } : task)))
  const replace = (idx: number, next: AutomationTaskItem) =>
    onChange(tasks.map((task, i) => (i === idx ? next : task)))
  const remove = (idx: number) => {
    const key = taskKeyOf(tasks[idx], idx)
    setCollapsedMap((prev) => {
      const next = { ...prev }
      delete next[key]
      return next
    })
    onChange(tasks.filter((_, i) => i !== idx))
  }
  const move = (idx: number, dir: -1 | 1) => {
    const target = idx + dir
    if (target < 0 || target >= tasks.length) return
    const next = tasks.slice()
    ;[next[idx], next[target]] = [next[target], next[idx]]
    onChange(next)
  }
  const add = () => {
    const created = newAutomationTask('', meta, taskDefs, { serverId: serverId ?? null })
    const key = taskKeyOf(created, tasks.length)
    setCollapsedMap((prev) => ({ ...prev, [key]: false }))
    onChange([...tasks, created])
  }

  const toggleCollapse = (key: string) =>
    setCollapsedMap((prev) => ({ ...prev, [key]: !prev[key] }))

  const setAllCollapsed = (collapsed: boolean) => {
    const next: Record<string, boolean> = {}
    tasks.forEach((task, idx) => {
      next[taskKeyOf(task, idx)] = collapsed
    })
    setCollapsedMap(next)
  }

  const showEmptyHint = useMemo(() => tasks.length === 0, [tasks.length])
  const hasDefs = taskDefs.length > 0

  return (
    <div className="space-y-2.5">
      {!hasDefs && (
        <p className="rounded-2xl bg-amber-50 px-3 py-2 text-xs text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
          {t('automation.task_defs_loading')}
        </p>
      )}

      {tasks.length >= 2 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-pastel-blue/25 bg-pastel-blue/5 px-3 py-1.5 dark:border-dream-border dark:bg-dream-bg/40">
          <span className="text-[11px] font-black text-gray-600 dark:text-gray-300">
            {t('automation.card.tasks_count', { count: tasks.length })}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setAllCollapsed(false)}
              className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/35 bg-white px-2 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <ChevronsUpDown size={11} />
              <span>{t('automation.tasks_expand_all')}</span>
            </button>
            <button
              type="button"
              onClick={() => setAllCollapsed(true)}
              className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/35 bg-white px-2 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <ChevronsDownUp size={11} />
              <span>{t('automation.tasks_collapse_all')}</span>
            </button>
          </div>
        </div>
      )}

      {tasks.map((task, idx) => {
        const key = taskKeyOf(task, idx)
        return (
          <TaskItemEditor
            key={key}
            task={task}
            index={idx}
            total={tasks.length}
            collapsed={Boolean(collapsedMap[key])}
            context={context}
            categories={taskCategories}
            taskDefs={taskDefs}
            servers={servers}
            backupProfiles={backupProfiles}
            credentials={creds}
            automationProfiles={profiles}
            discordTemplates={templates}
            onToggleCollapse={() => toggleCollapse(key)}
            onChange={(patch) => update(idx, patch)}
            onMove={(dir) => move(idx, dir)}
            onRemove={() => remove(idx)}
            onReplaceTaskType={(next) => replace(idx, next)}
          />
        )
      })}

      {showEmptyHint && (
        <div className="flex items-center justify-center gap-1 rounded-2xl border-2 border-dashed border-pastel-blue/30 px-4 py-6 text-center text-xs text-gray-400 dark:border-dream-border">
          <span>{t('automation.no_tasks')}</span>
          <Tooltip text={t('automation.no_tasks_tip')} />
        </div>
      )}

      <button
        type="button"
        onClick={add}
        disabled={!hasDefs}
        className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-pastel-blue/50 bg-pastel-blue/35 px-4 py-2 text-xs font-black text-gray-800 shadow-btn transition hover:-translate-y-0.5 hover:bg-pastel-blue/50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white dark:hover:bg-dream-border/60"
      >
        <Plus size={14} /> {t('automation.add_task')}
      </button>
    </div>
  )
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side validation helper and shared scope metadata for scheduler profile forms.
 * JA: スケジューラプロファイル編集フォームの保存前バリデーションおよび共有スコープ定義ヘルパー。
 */

import { validateCronSyntax } from './cron'
import { findTaskDefinition, visibleFieldsForParams } from './taskDefinitions'
import type { DiscordCredentialSetSafe, SchedulerTaskItem, TaskDefinition } from './taskTypes'
import type { ConditionLeaf, ConditionNode, NormalizedProfileConfig } from './types'

export const DISCORD_SNOWFLAKE_RE = /^\d{17,20}$/

export type SchedulerFormTabId = 'basic' | 'schedule' | 'conditions' | 'execution' | 'tasks'

/**
 * EN: Condition categories bound to an individual Minecraft server instance.
 * JA: 個別の Minecraft サーバーインスタンスに紐づく条件カテゴリ一覧。
 */
export const SERVER_SCOPED_CONDITION_CATEGORIES: ReadonlySet<string> = new Set([
  'server_state',
  'mc_perf',
  'player',
  'world',
  'backup',
  'log',
  'update',
])

/**
 * EN: Task types that require an explicit target server ID when configured in Global Scheduler.
 * JA: 全体スケジューラーで設定する際に対象サーバーの指定が必須となるタスク種別一覧。
 */
export const SERVER_REQUIRED_TASK_TYPES: ReadonlySet<string> = new Set([
  'server_start',
  'server_stop',
  'server_restart',
  'server_force_stop',
  'server_force_restart',
  'backup_run_profile',
  'clone_server',
  'command',
])

/**
 * EN: Count leaf condition nodes recursively within a condition tree.
 * JA: 条件ツリー内のリーフ条件ノード数を再帰的に集計する。
 */
export function countConditionLeaves(node: ConditionNode | any): number {
  if (!node || typeof node !== 'object') return 0
  if (node.type === 'group') {
    return Array.isArray(node.children)
      ? node.children.reduce((acc: number, child: any) => acc + countConditionLeaves(child), 0)
      : 0
  }
  return 1
}

function collectConditionLeaves(node: ConditionNode | undefined): ConditionLeaf[] {
  if (!node) return []
  if ((node as any).type === 'group') {
    const out: ConditionLeaf[] = []
    for (const child of (node as any).children || []) {
      out.push(...collectConditionLeaves(child))
    }
    return out
  }
  return [node as ConditionLeaf]
}

function isBlankValue(v: any): boolean {
  if (v === null || v === undefined) return true
  if (typeof v === 'string') return v.trim() === ''
  if (Array.isArray(v)) return v.length === 0
  return false
}

export interface ValidateProfileFormInput {
  name: string
  config: NormalizedProfileConfig
  tasks: SchedulerTaskItem[]
  serverId?: string
  taskDefs: TaskDefinition[]
  credentials?: DiscordCredentialSetSafe[]
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Validate profile name, schedule rules, scoped condition targets, and task fields before saving or dry-running.
 * JA: 保存または下書きドライラン前にプロファイル名・スケジュール設定・条件対象サーバー・タスク必須項目を検証する。
 */
export function validateProfileForm({
  name,
  config,
  tasks,
  serverId,
  taskDefs,
  credentials = [],
  t,
}: ValidateProfileFormInput): { error: string | null; tab?: SchedulerFormTabId } {
  if (!name || !name.trim()) {
    return { error: t('scheduler.validation.name_required'), tab: 'basic' }
  }

  const sched = config.schedule
  if (sched.kind === 'cron') {
    const syntax = validateCronSyntax(sched.cron)
    if (!syntax.ok) {
      return { error: t('scheduler.validation.cron_invalid'), tab: 'schedule' }
    }
  } else if (sched.kind === 'interval') {
    const n = Number(sched.interval_seconds)
    if (!Number.isFinite(n) || n < 1) {
      return { error: t('scheduler.validation.interval_invalid'), tab: 'schedule' }
    }
  } else if (sched.kind === 'once' && !String(sched.run_at || '').trim()) {
    return { error: t('scheduler.validation.run_at_required'), tab: 'schedule' }
  }

  if (!serverId) {
    const leaves = collectConditionLeaves(config.conditions)
    for (let i = 0; i < leaves.length; i++) {
      const leaf = leaves[i]
      if (
        SERVER_SCOPED_CONDITION_CATEGORIES.has(leaf.category) &&
        isBlankValue(leaf.target_server_id)
      ) {
        return {
          error: t('scheduler.validation.condition_server_required', { index: i + 1 }),
          tab: 'conditions',
        }
      }
    }
  }

  if (tasks.length === 0) {
    return { error: t('scheduler.validation.tasks_empty'), tab: 'tasks' }
  }

  const context = serverId ? 'server' : 'global'
  for (let i = 0; i < tasks.length; i++) {
    const task = tasks[i]
    if (task.enabled === false) continue
    if (!task.task_type) {
      return { error: t('scheduler.validation.task_type_required', { index: i + 1 }), tab: 'tasks' }
    }
    if (
      !serverId &&
      SERVER_REQUIRED_TASK_TYPES.has(task.task_type) &&
      isBlankValue(task.server_id || task.params?.server_id)
    ) {
      return { error: t('scheduler.validation.task_server_required', { index: i + 1 }), tab: 'tasks' }
    }
    const def = findTaskDefinition(taskDefs, task.task_type)
    if (!def) {
      return { error: t('scheduler.task_type_unknown', { index: i + 1 }), tab: 'tasks' }
    }
    const fields = visibleFieldsForParams(def.schema, context, task.params || {})
    for (const field of fields) {
      if (!field.required) continue
      const v = field.name === 'server_id' ? task.server_id : (task.params || {})[field.name]
      if (isBlankValue(v)) {
        return {
          error: t('scheduler.validation.task_param_required', {
            index: i + 1,
            field: t(field.label_key),
          }),
          tab: 'tasks',
        }
      }
    }
    if (task.task_type === 'discord_send') {
      const p = task.params || {}
      const mode = String(p.mode || 'webhook').toLowerCase()
      if (mode === 'bot') {
        const ch = String(p.channel_id || '').trim()
        if (ch && !DISCORD_SNOWFLAKE_RE.test(ch)) {
          return {
            error: t('scheduler.validation.discord_channel_invalid', { index: i + 1 }),
            tab: 'tasks',
          }
        }
        const credId = String(p.bot_credential_id || '').trim()
        const cred = credentials.find((c) => c.id === credId && c.kind === 'bot')
        if (!ch && cred && !cred.has_default_channel_id) {
          return {
            error: t('scheduler.validation.discord_channel_required', { index: i + 1 }),
            tab: 'tasks',
          }
        }
      }
      const hasContent = typeof p.content === 'string' && p.content.trim().length > 0
      const hasRaw = typeof p.raw_payload_json === 'string' && p.raw_payload_json.trim().length > 0
      const hasEmbed =
        Boolean(p.embed_enabled) &&
        Boolean(
          (typeof p.embed_title === 'string' && p.embed_title.trim()) ||
            (typeof p.embed_description === 'string' && p.embed_description.trim()) ||
            (typeof p.embed_footer === 'string' && p.embed_footer.trim()) ||
            (typeof p.embed_thumbnail_url === 'string' && p.embed_thumbnail_url.trim()) ||
            (typeof p.embed_image_url === 'string' && p.embed_image_url.trim()) ||
            (Array.isArray(p.embed_fields) && p.embed_fields.length > 0),
        )
      if (!hasContent && !hasEmbed && !hasRaw) {
        return {
          error: t('scheduler.validation.discord_payload_empty', { index: i + 1 }),
          tab: 'tasks',
        }
      }
    }
  }

  return { error: null }
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side validation helper and shared scope metadata for automation profile forms.
 * JA: オートメーションプロファイル編集フォームの保存前バリデーションおよび共有スコープ定義ヘルパー。
 */

import { validateCronSyntax } from './cron'
import { findTaskDefinition, visibleFieldsForParams } from './taskDefinitions'
import type { DiscordCredentialSetSafe, AutomationTaskItem, TaskDefinition } from './taskTypes'
import {
  RECENT_EVENT_CATEGORY,
  STATE_CHANGED,
  type AutomationDefinition,
  type AutomationDefinitions,
  type ConditionLeaf,
  type ConditionNode,
} from './types'

export const DISCORD_SNOWFLAKE_RE = /^\d{17,20}$/

export type AutomationFormTabId = 'basic' | 'trigger' | 'conditions' | 'tasks' | 'execution'

/**
 * EN: Task types that require an explicit target server ID when configured in Global Automation.
 * JA: 全体オートメーションで設定する際に対象サーバーの指定が必須となるタスク種別一覧。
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
  'world_reset',
])

/**
 * EN: Flatten a condition tree into its leaves in display order.
 * JA: 条件ツリーを表示順のリーフ一覧へ平坦化する。
 */
export function collectConditionLeaves(node: ConditionNode | null | undefined): ConditionLeaf[] {
  if (!node) return []
  return node.type === 'group' ? node.children.flatMap(collectConditionLeaves) : [node]
}

const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/

function checkLeaves(
  node: ConditionNode | null,
  defs: AutomationDefinitions | null | undefined,
  requireServer: boolean,
  t: ValidateProfileFormInput['t'],
): string | null {
  const leaves = collectConditionLeaves(node)
  for (let i = 0; i < leaves.length; i++) {
    const leaf = leaves[i]
    const isEvent = leaf.category === RECENT_EVENT_CATEGORY
    const eventDef = isEvent ? defs?.events.find((e) => e.id === leaf.kind) : undefined
    const kindDef = defs?.condition_kinds.find((k) => k.category === leaf.category && k.id === leaf.kind)
    const needsServer = isEvent ? eventDef?.scope === 'server' : Boolean(kindDef?.server_scoped)
    if (requireServer && needsServer && isBlankValue(leaf.target_server_id)) {
      return t('automation.validation.condition_server_required', { index: i + 1 })
    }
    if (eventDef?.filter_required && isBlankValue(leaf.filter?.value)) {
      return t('automation.validation.event_filter_required')
    }
    if (kindDef?.value_type === 'time_range' && !(TIME_RE.test(leaf.value ?? '') && TIME_RE.test(leaf.value2 ?? ''))) {
      return t('automation.validation.time_range_required')
    }
    if (kindDef && ['number', 'percent'].includes(kindDef.value_type) && isBlankValue(leaf.value)) {
      return t('automation.validation.condition_value_required', { index: i + 1 })
    }
  }
  return null
}

function isBlankValue(v: any): boolean {
  if (v === null || v === undefined) return true
  if (typeof v === 'string') return v.trim() === ''
  if (Array.isArray(v)) return v.length === 0
  return false
}

export interface ValidateProfileFormInput {
  name: string
  definition: AutomationDefinition
  definitions?: AutomationDefinitions | null
  tasks: AutomationTaskItem[]
  serverId?: string
  groupId?: string
  taskDefs: TaskDefinition[]
  credentials?: DiscordCredentialSetSafe[]
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Validate profile name, the trigger, conditions, and task fields before saving or dry-running.
 * JA: 保存または下書きドライラン前に名前・トリガー・条件・タスク必須項目を検証する。
 */
export function validateProfileForm({
  name,
  definition,
  definitions,
  tasks,
  serverId,
  groupId,
  taskDefs,
  credentials = [],
  t,
}: ValidateProfileFormInput): { error: string | null; tab?: AutomationFormTabId } {
  if (!name || !name.trim()) {
    return { error: t('automation.validation.name_required'), tab: 'basic' }
  }

  const { trigger } = definition
  if (trigger.type === 'event') {
    if (trigger.events.length === 0) {
      return { error: t('automation.validation.event_required'), tab: 'trigger' }
    }
    for (const spec of trigger.events) {
      if (spec.kind === STATE_CHANGED) {
        if (collectConditionLeaves(spec.condition).length === 0) {
          return { error: t('automation.validation.state_condition_required'), tab: 'trigger' }
        }
        const problem = checkLeaves(spec.condition, definitions, !serverId, t)
        if (problem) return { error: problem, tab: 'trigger' }
        continue
      }
      const eventDef = definitions?.events.find((e) => e.id === spec.kind)
      if (!serverId && eventDef?.scope === 'server' && isBlankValue(spec.target_server_id)) {
        return { error: t('automation.validation.event_server_required'), tab: 'trigger' }
      }
      if (eventDef?.filter_required && isBlankValue(spec.filter?.value)) {
        return { error: t('automation.validation.event_filter_required'), tab: 'trigger' }
      }
    }
  } else if (trigger.kind === 'cron' && !validateCronSyntax(trigger.cron).ok) {
    return { error: t('automation.validation.cron_invalid'), tab: 'trigger' }
  } else if (trigger.kind === 'interval' && !(Number(trigger.interval_seconds) >= 1)) {
    return { error: t('automation.validation.interval_invalid'), tab: 'trigger' }
  } else if (trigger.kind === 'once' && isBlankValue(trigger.run_at)) {
    return { error: t('automation.validation.run_at_required'), tab: 'trigger' }
  }

  const conditionProblem = checkLeaves(definition.conditions, definitions, !serverId, t)
  if (conditionProblem) return { error: conditionProblem, tab: 'conditions' }

  if (tasks.length === 0) {
    return { error: t('automation.validation.tasks_empty'), tab: 'tasks' }
  }

  const context = serverId ? 'server' : groupId ? 'group' : 'global'
  for (let i = 0; i < tasks.length; i++) {
    const task = tasks[i]
    if (task.enabled === false) continue
    if (!task.task_type) {
      return { error: t('automation.validation.task_type_required', { index: i + 1 }), tab: 'tasks' }
    }
    if (
      !serverId &&
      SERVER_REQUIRED_TASK_TYPES.has(task.task_type) &&
      isBlankValue(task.server_id || task.params?.server_id)
    ) {
      return { error: t('automation.validation.task_server_required', { index: i + 1 }), tab: 'tasks' }
    }
    const def = findTaskDefinition(taskDefs, task.task_type)
    if (!def) {
      return { error: t('automation.task_type_unknown', { index: i + 1 }), tab: 'tasks' }
    }
    const fields = visibleFieldsForParams(def.schema, context, task.params || {})
    for (const field of fields) {
      if (!field.required) continue
      const v = field.name === 'server_id' ? task.server_id : (task.params || {})[field.name]
      if (isBlankValue(v)) {
        return {
          error: t('automation.validation.task_param_required', {
            index: i + 1,
            field: t(field.label_key),
          }),
          tab: 'tasks',
        }
      }
    }
    if (task.task_type === 'world_reset' && task.params?.backup_enabled === false && !task.params?.backup_disabled_ack) {
      return { error: t('automation.world_reset.ack_required', { index: i + 1 }), tab: 'tasks' }
    }
    if (task.task_type === 'discord_send') {
      const p = task.params || {}
      const mode = String(p.mode || 'webhook').toLowerCase()
      if (mode === 'bot') {
        const ch = String(p.channel_id || '').trim()
        if (ch && !DISCORD_SNOWFLAKE_RE.test(ch)) {
          return {
            error: t('automation.validation.discord_channel_invalid', { index: i + 1 }),
            tab: 'tasks',
          }
        }
        const credId = String(p.bot_credential_id || '').trim()
        const cred = credentials.find((c) => c.id === credId && c.kind === 'bot')
        if (!ch && cred && !cred.has_default_channel_id) {
          return {
            error: t('automation.validation.discord_channel_required', { index: i + 1 }),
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
          error: t('automation.validation.discord_payload_empty', { index: i + 1 }),
          tab: 'tasks',
        }
      }
    }
  }

  return { error: null }
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side task type definitions, parameter schemas, and category catalog for automation tasks.
 * JA: オートメーションタスク種別、パラメータスキーマ、およびカテゴリカタログのフロント側定義。
 */

import type {
  EmbedFieldPair,
  HeaderPair,
  AutomationTaskItem,
  ShowWhen,
  TaskCategoryDef,
  TaskCommonMetaDefaults,
  TaskContext,
  TaskDefinition,
  TaskFieldDef,
} from './taskTypes'

/**
 * EN: Default fallback task metadata when backend definitions are not yet loaded.
 * JA: バックエンド定義未取得時の既定タスクメタデータフォールバック。
 */
export const FALLBACK_TASK_META: TaskCommonMetaDefaults = {
  enabled: true,
  continue_on_failure: false,
  retry_count: 0,
  retry_interval_seconds: 5,
  timeout_seconds: 0,
  label: '',
}

/**
 * EN: Task type legacy alias mapping matching backend resolution specifications.
 * JA: バックエンド解決仕様と一致するタスク種別の旧エイリアスマッピング。
 */
export const TASK_TYPE_ALIASES: Record<string, string> = {
  start: 'server_start',
  stop: 'server_stop',
  restart: 'server_restart',
  force_stop: 'server_force_stop',
  force_restart: 'server_force_restart',
  backup: 'backup_run_profile',
  broadcast: 'notify',
  send_command: 'command',
}

export function resolveTaskType(raw: string | undefined | null): string {
  if (!raw) return ''
  return TASK_TYPE_ALIASES[raw] ?? raw
}

export function newTaskUid(): string {
  return `tk-${Math.random().toString(36).slice(2, 10)}`
}

export function tasksByCategory(
  defs: TaskDefinition[],
  categoryId: string,
  context: TaskContext,
): TaskDefinition[] {
  return defs.filter(
    (d) => d.category === categoryId && d.contexts.includes(context),
  )
}

export function findTaskDefinition(
  defs: TaskDefinition[] | undefined | null,
  taskType: string,
): TaskDefinition | undefined {
  if (!defs) return undefined
  return defs.find((d) => d.task_type === taskType)
}

export function findCategoryDef(
  cats: TaskCategoryDef[] | undefined | null,
  categoryId: string,
): TaskCategoryDef | undefined {
  if (!cats) return undefined
  return cats.find((c) => c.id === categoryId)
}

export function categoryOfTask(
  defs: TaskDefinition[] | undefined | null,
  taskType: string,
): string {
  return findTaskDefinition(defs, taskType)?.category ?? ''
}

export function newAutomationTask(
  taskType: string,
  meta: TaskCommonMetaDefaults,
  defs: TaskDefinition[] | undefined,
  options: { serverId?: string | null } = {},
): AutomationTaskItem {
  const def = findTaskDefinition(defs, taskType)
  const params: Record<string, any> = {}
  for (const field of def?.schema ?? []) {
    if (field.default !== undefined && field.default !== null) {
      params[field.name] = field.default
    }
  }
  return {
    uid: newTaskUid(),
    task_type: taskType,
    enabled: meta.enabled,
    continue_on_failure: meta.continue_on_failure,
    retry_count: meta.retry_count,
    retry_interval_seconds: meta.retry_interval_seconds,
    timeout_seconds: meta.timeout_seconds,
    label: meta.label,
    server_id: options.serverId ?? null,
    params,
  }
}

export function migrateTaskArray(
  raw: any,
  meta: TaskCommonMetaDefaults,
  defaultServerId?: string | null,
): AutomationTaskItem[] {
  if (!Array.isArray(raw)) return []
  return raw.map((item) => migrateSingleTask(item, meta, defaultServerId))
}

function migrateSingleTask(
  raw: any,
  meta: TaskCommonMetaDefaults,
  defaultServerId?: string | null,
): AutomationTaskItem {
  if (!raw || typeof raw !== 'object') {
    return {
      uid: newTaskUid(),
      task_type: '',
      ...meta,
      server_id: defaultServerId ?? null,
      params: {},
    }
  }
  const taskType = resolveTaskType(raw.task_type ?? raw.type)
  const isNewShape = raw.params && typeof raw.params === 'object'
  let params: Record<string, any> = {}
  if (isNewShape) {
    params = { ...raw.params }
  } else {
    const META_KEYS = new Set([
      'type', 'task_type', 'enabled', 'continue_on_failure', 'retry_count',
      'retry_interval_seconds', 'timeout_seconds', 'label', 'server_id', 'params',
      'uid',
    ])
    for (const key of Object.keys(raw)) {
      if (META_KEYS.has(key)) continue
      params[key] = raw[key]
    }
  }
  if (taskType === 'wait' && params.mode == null) {
    if (typeof params.seconds === 'number' && params.seconds > 0) {
      params.mode = 'relative'
    }
  }
  if (taskType === 'notify') {
    if (params.title == null && typeof params.message === 'string') {
      params.title = params.message
    }
    if (params.body == null) {
      if (typeof params.message === 'string') params.body = params.message
      else if (typeof params.payload === 'string') params.body = params.payload
    }
  }
  const serverId =
    raw.server_id ?? params.server_id ?? defaultServerId ?? null
  if (serverId) params.server_id = serverId
  return {
    uid: newTaskUid(),
    task_type: taskType,
    enabled: raw.enabled ?? meta.enabled,
    continue_on_failure: !!(raw.continue_on_failure ?? meta.continue_on_failure),
    retry_count: Math.max(0, Number(raw.retry_count ?? meta.retry_count) || 0),
    retry_interval_seconds: Math.max(
      0,
      Number(raw.retry_interval_seconds ?? meta.retry_interval_seconds) || 0,
    ),
    timeout_seconds: Math.max(
      0,
      Number(raw.timeout_seconds ?? meta.timeout_seconds) || 0,
    ),
    label: String(raw.label ?? meta.label ?? ''),
    server_id: serverId,
    params,
  }
}

export function serializeTaskArray(
  items: AutomationTaskItem[],
  defs?: TaskDefinition[] | null,
): any[] {
  return items.map((it) => {
    const rest: Omit<AutomationTaskItem, 'uid'> & { uid?: string } = { ...it }
    delete rest.uid
    const params = defs
      ? prunedParamsForDefs(rest as AutomationTaskItem, defs)
      : prunedParams(rest as AutomationTaskItem)
    return { ...rest, params }
  })
}

export function visibleFields(
  schema: TaskFieldDef[] | undefined | null,
  context: TaskContext,
): TaskFieldDef[] {
  if (!schema) return []
  return schema.filter((f) => {
    if (f.server_scope_only && context === 'global') return false
    if (f.global_scope_only && context === 'server') return false
    return true
  })
}

export function isShowWhenSatisfied(
  cond: ShowWhen | undefined,
  params: Record<string, any>,
): boolean {
  if (!cond) return true
  for (const [key, expected] of Object.entries(cond)) {
    const actual = params?.[key]
    if (Array.isArray(expected)) {
      if (!expected.includes(actual)) return false
    } else {
      if (actual !== expected) return false
    }
  }
  return true
}

/**
 * EN: Evaluate disabled_when conditions using same predicate format as show_when.
 * JA: show_whenと同一の述語形式でdisabled_when条件を評価する。
 */
export function isDisabledWhenSatisfied(
  cond: ShowWhen | undefined,
  params: Record<string, any>,
): boolean {
  if (!cond) return false
  return isShowWhenSatisfied(cond, params)
}

export function visibleFieldsForParams(
  schema: TaskFieldDef[] | undefined | null,
  context: TaskContext,
  params: Record<string, any>,
): TaskFieldDef[] {
  return visibleFields(schema, context).filter((f) =>
    isShowWhenSatisfied(f.show_when, params),
  )
}

export function splitBasicAdvanced(
  fields: TaskFieldDef[],
): { basic: TaskFieldDef[]; advanced: TaskFieldDef[] } {
  const basic: TaskFieldDef[] = []
  const advanced: TaskFieldDef[] = []
  for (const f of fields) {
    if (f.advanced) advanced.push(f)
    else basic.push(f)
  }
  return { basic, advanced }
}

export function prunedParams(task: AutomationTaskItem): Record<string, any> {
  const out: Record<string, any> = { ...(task.params || {}) }
  if (task.server_id) out.server_id = task.server_id
  return out
}

export function prunedParamsForDefs(
  task: AutomationTaskItem,
  defs: TaskDefinition[],
): Record<string, any> {
  const def = findTaskDefinition(defs, task.task_type)
  const params = task.params || {}
  if (!def) {
    return prunedParams(task)
  }
  const visibleNames = new Set<string>()
  for (const field of def.schema || []) {
    if (isShowWhenSatisfied(field.show_when, params)) {
      visibleNames.add(field.name)
    }
  }
  const out: Record<string, any> = {}
  for (const [k, v] of Object.entries(params)) {
    if (visibleNames.has(k)) out[k] = v
  }
  if (task.server_id) out.server_id = task.server_id
  return out
}

export function applyTaskTypeChange(
  current: AutomationTaskItem,
  newTaskType: string,
  defs: TaskDefinition[] | undefined,
): AutomationTaskItem {
  const def = findTaskDefinition(defs, newTaskType)
  const nextParams: Record<string, any> = {}
  for (const field of def?.schema ?? []) {
    if (current.params[field.name] !== undefined) {
      nextParams[field.name] = current.params[field.name]
    } else if (field.default !== undefined && field.default !== null) {
      nextParams[field.name] = field.default
    }
  }
  if (current.server_id) nextParams.server_id = current.server_id
  return { ...current, task_type: newTaskType, params: nextParams }
}

// --------------------------------------------------------------------------
// headers / weekdays / embed_fields の正規化
// --------------------------------------------------------------------------
export function normalizeHeaders(raw: any): HeaderPair[] {
  if (!Array.isArray(raw)) {
    if (raw && typeof raw === 'object') {
      return Object.entries(raw).map(([name, value]) => ({
        name: String(name),
        value: value == null ? '' : String(value),
      }))
    }
    return []
  }
  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item: any) => ({
      name: String(item.name ?? item.key ?? '').trim(),
      value: item.value == null ? '' : String(item.value),
    }))
}

export function normalizeWeekdays(raw: any): number[] {
  if (!Array.isArray(raw)) return []
  const set = new Set<number>()
  for (const item of raw) {
    const n = Number(item)
    if (Number.isFinite(n) && n >= 0 && n <= 6) set.add(n)
  }
  return Array.from(set).sort((a, b) => a - b)
}

export function normalizeEmbedFields(raw: any): EmbedFieldPair[] {
  if (!Array.isArray(raw)) return []
  return raw
    .filter((item) => item && typeof item === 'object')
    .map((item: any) => ({
      name: String(item.name ?? '').trim(),
      value: String(item.value ?? ''),
      inline: !!item.inline,
    }))
}

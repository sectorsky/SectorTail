/**
 * EN: Migration normalizer converting legacy trigger configurations to unified scheduler models.
 * JA: 旧形式のトリガー設定構造を新統合スケジューラモデルへ読み替えるマイグレーション関数。
 */

import { defaultProfileConfig, newConditionLeaf, newId } from './defaults'
import { parseCronToFields } from './cron'
import type { NormalizedProfileConfig } from './types'

/**
 * EN: List of deprecated condition tuples removed from current UI builder.
 * JA: 現在のUIビルダーから削除された非推奨条件タプルの一覧。
 */
export const OBSOLETE_CONDITION_KINDS: ReadonlyArray<readonly [string, string]> = [
  ['host', 'logon'],
  ['host', 'idle'],
  ['host', 'wake_from_sleep'],
  ['player', 'join_during_sleep'],
  ['player', 'permission_group'],
  ['player', 'afk_count'],
  ['log', 'missing_log'],
  ['manual', 'logon'],
  ['manual', 'session_changed'],
  ['manual', 'idle'],
  ['manual', 'wake_from_sleep'],
]

export function isObsoleteCondition(category: string, kind: string): boolean {
  return OBSOLETE_CONDITION_KINDS.some(([c, k]) => c === category && k === kind)
}

export function migrateTriggerConfig(
  triggerType: string | undefined,
  triggerConfigRaw: string | undefined,
  serverId?: string,
): NormalizedProfileConfig {
  const base = defaultProfileConfig(serverId)
  let cfg: any = {}
  try {
    cfg = JSON.parse(triggerConfigRaw || '{}') || {}
  } catch {
    cfg = {}
  }
  if (cfg.version && Number(cfg.version) >= 2) {
    return mergeWithDefaults(base, cfg)
  }
  if (triggerType === 'cron') {
    const cron = cfg.cron || '0 3 * * *'
    base.schedule.kind = 'cron'
    base.schedule.cron = cron
    base.schedule.builder_state = {
      mode: 'easy',
      preset: '',
      fields: parseCronToFields(cron, '0', '*'),
    }
    return base
  }
  if (triggerType === 'resource') {
    base.schedule.kind = 'manual'
    const metric = cfg.metric === 'ram' ? 'ram_percent' : 'cpu_percent'
    const leaf = newConditionLeaf('host', metric)
    leaf.operator = 'ge'
    leaf.value = Number(cfg.threshold) || 90
    base.conditions.children = [leaf]
    return base
  }
  return base
}

export function serializeProfileConfig(cfg: NormalizedProfileConfig): string {
  return JSON.stringify(cfg)
}

function mergeWithDefaults(base: NormalizedProfileConfig, cfg: any): NormalizedProfileConfig {
  // ExecutionControl の旧フィールドを吸収して落とす
  const execRaw = cfg.execution || {}
  const execMerged = {
    ...base.execution,
    only_when_empty: !!execRaw.only_when_empty,
    only_when_running: !!execRaw.only_when_running,
    only_when_stopped: !!execRaw.only_when_stopped,
    only_when_healthy: !!execRaw.only_when_healthy,
    only_when_unhealthy: !!execRaw.only_when_unhealthy,
    only_when_maintenance: !!execRaw.only_when_maintenance,
    if_already_running: execRaw.if_already_running || 'skip',
    exclusive_group: execRaw.exclusive_group || '',
    max_runs_per_period: Number(execRaw.max_runs_per_period || 0),
    period_seconds: Number(execRaw.period_seconds || 0),
    // require_user_approval は廃止 — require_confirmation に統合する
    require_confirmation:
      !!execRaw.require_confirmation || !!execRaw.require_user_approval,
    include_tags: Array.isArray(execRaw.include_tags) ? execRaw.include_tags : [],
    exclude_tags: Array.isArray(execRaw.exclude_tags) ? execRaw.exclude_tags : [],
  }

  const merged: NormalizedProfileConfig = {
    version: 2,
    schedule: { ...base.schedule, ...(cfg.schedule || {}) },
    conditions: cfg.conditions ? sanitizeConditionTree(cfg.conditions) : base.conditions,
    execution: execMerged,
    targets: { ...base.targets, ...(cfg.targets || {}) },
  }
  if (!merged.schedule.builder_state) {
    merged.schedule.builder_state = {
      mode: 'advanced',
      preset: '',
      fields: parseCronToFields(merged.schedule.cron, merged.schedule.seconds, merged.schedule.year),
    }
  }
  if (merged.schedule.builder_state?.preset === 'yearly') {
    merged.schedule.builder_state = {
      ...merged.schedule.builder_state,
      preset: '',
    }
  }
  return merged
}

/**
 * EN: Map legacy schema categories and operators to current unified scheduler specifications.
 * JA: 旧スキーマのカテゴリおよび演算子を新統合スケジューラ仕様へ読み替える。
 */
function migrateLeafShape(node: any): any {
  const category = node.category || 'host'
  let kind = node.kind || 'cpu_percent'
  let operator = node.operator || 'eq'
  let value = node.value

  // host.net_anomaly / host.idle (※ idle は現在は廃止) — 旧 bool → event 型読み替え
  if (category === 'host' && kind === 'net_anomaly') {
    operator = 'occurred'
    value = ''
  }
  // mc_perf.chunk_load_load → mc_perf.chunk_loads_per_sec
  if (category === 'mc_perf' && kind === 'chunk_load_load') {
    kind = 'chunk_loads_per_sec'
  }

  // UI から削除された条件は安全な代替条件 (host.cpu_percent ge 0) に読み替える。
  // ※「常時 ge 0」のため事実上どんなホストでも True 評価になりかねないので、
  //   代替後のリーフは negate=true を立てて、保存済みプロファイルが
  //   削除された条件の意味で勝手に発火することを防ぐ (= 従来仕様の意図に近い停止状態)。
  if (isObsoleteCondition(category, kind)) {
    return {
      ...node,
      _was_obsolete: true,
      _obsolete_kind: `${category}.${kind}`,
      category: 'host',
      kind: 'cpu_percent',
      operator: 'ge',
      value: 0,
      negate: true,
    }
  }
  return { ...node, category, kind, operator, value }
}

function sanitizeConditionTree(node: any): any {
  if (!node || typeof node !== 'object') {
    return { id: newId('g'), type: 'group', op: 'and', negate: false, children: [] }
  }
  if (node.type === 'group') {
    return {
      id: node.id || newId('g'),
      type: 'group',
      op: node.op === 'or' ? 'or' : 'and',
      negate: !!node.negate,
      children: (node.children || []).map(sanitizeConditionTree),
    }
  }
  const migrated = migrateLeafShape(node)
  return {
    id: migrated.id || newId('c'),
    type: 'leaf',
    category: migrated.category,
    kind: migrated.kind,
    operator: migrated.operator,
    value: migrated.value,
    value2: migrated.value2,
    duration_seconds: Number(migrated.duration_seconds || 0),
    within_seconds: Number(migrated.within_seconds || 0),
    debounce_seconds: Number(migrated.debounce_seconds || 0),
    cooldown_seconds: Number(migrated.cooldown_seconds || 0),
    occurrences: Number(migrated.occurrences || 0),
    occurrences_window_seconds: Number(migrated.occurrences_window_seconds || 0),
    edge: migrated.edge || '',
    negate: !!migrated.negate,
    target_server_id: migrated.target_server_id || '',
  }
}

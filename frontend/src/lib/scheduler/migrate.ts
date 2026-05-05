/**
 * 旧 trigger_config (cron / resource) → 新統合モデル (NormalizedProfileConfig)
 * への変換と、その逆 (シリアライズ) を担当する。
 *
 * 既存データを壊さず、UI 側で常に新モデルとして扱えるようにする。
 */
import { defaultProfileConfig, newConditionLeaf, newId } from './defaults'
import { parseCronToFields } from './cron'
import type { NormalizedProfileConfig } from './types'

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
  const merged: NormalizedProfileConfig = {
    version: 2,
    schedule: { ...base.schedule, ...(cfg.schedule || {}) },
    conditions: cfg.conditions ? sanitizeConditionTree(cfg.conditions) : base.conditions,
    execution: { ...base.execution, ...(cfg.execution || {}) },
    targets: { ...base.targets, ...(cfg.targets || {}) },
  }
  if (!merged.schedule.builder_state) {
    merged.schedule.builder_state = {
      mode: 'advanced',
      preset: '',
      fields: parseCronToFields(merged.schedule.cron, merged.schedule.seconds, merged.schedule.year),
    }
  }
  return merged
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
  return {
    id: node.id || newId('c'),
    type: 'leaf',
    category: node.category || 'host',
    kind: node.kind || 'cpu_percent',
    operator: node.operator || 'ge',
    value: node.value,
    value2: node.value2,
    duration_seconds: Number(node.duration_seconds || 0),
    within_seconds: Number(node.within_seconds || 0),
    debounce_seconds: Number(node.debounce_seconds || 0),
    cooldown_seconds: Number(node.cooldown_seconds || 0),
    occurrences: Number(node.occurrences || 0),
    occurrences_window_seconds: Number(node.occurrences_window_seconds || 0),
    edge: node.edge || '',
    negate: !!node.negate,
    target_server_id: node.target_server_id || '',
  }
}

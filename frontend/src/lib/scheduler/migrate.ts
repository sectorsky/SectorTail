/**
 * 旧 trigger_config (cron / resource) → 新統合モデル (NormalizedProfileConfig)
 * への変換と、その逆 (シリアライズ) を担当する。
 *
 * 既存データを壊さず、UI 側で常に新モデルとして扱えるようにする。
 *
 * [Fix ⑥] 旧 host.net_anomaly / host.idle が bool 値で保存されていた場合、
 *           新形式 (event 型) に読み替える。
 *           旧 mc_perf.chunk_load_load は新名 mc_perf.chunk_loads_per_sec
 *           へリネームされたため、保存値を読み替える。
 * [Fix ③]   旧 builder_state.preset = "yearly" の保存値はプリセット一覧から
 *           外れたが、cron 式そのもの ("0 3 1 1 *") は ScheduleSpec 側に
 *           残っているので互換性は保たれる。preset を空に倒すだけで OK。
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
  // [Fix ③] 削除されたプリセット (yearly) を参照していたら空に倒す
  if (merged.schedule.builder_state?.preset === 'yearly') {
    merged.schedule.builder_state = {
      ...merged.schedule.builder_state,
      preset: '',
    }
  }
  return merged
}

/** 旧スキーマの category/kind/operator を新スキーマに読み替える。 */
function migrateLeafShape(node: any): any {
  let category = node.category || 'host'
  let kind = node.kind || 'cpu_percent'
  let operator = node.operator || 'eq'
  let value = node.value

  // [Fix ⑥] host.net_anomaly / host.idle がイベント型化したことに伴う読み替え
  if (category === 'host' && (kind === 'net_anomaly' || kind === 'idle')) {
    operator = 'occurred'
    value = ''
  }
  // [Fix ⑧] mc_perf.chunk_load_load → mc_perf.chunk_loads_per_sec
  if (category === 'mc_perf' && kind === 'chunk_load_load') {
    kind = 'chunk_loads_per_sec'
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

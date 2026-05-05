/**
 * 新スケジューラモデルのデフォルト値生成ヘルパー。
 *
 * [Fix ⑦] 条件カテゴリ並び順は host 先頭になったが、新規条件 leaf の
 *         デフォルトカテゴリ/種別 は元から host/cpu_percent のため変更なし。
 */
import type {
  ConditionGroup,
  ConditionLeaf,
  CronFieldSpec,
  CronFieldsState,
  ExecutionControl,
  NormalizedProfileConfig,
  ScheduleSpec,
  TargetSelector,
} from './types'

export const DEFAULT_CRON = '0 3 * * *'

export function newId(prefix = 'c'): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 9)}`
}

export function defaultCronField(): CronFieldSpec {
  return { mode: 'any' }
}

export function defaultCronFields(): CronFieldsState {
  return {
    second: { mode: 'single', value: 0 },
    minute: { mode: 'single', value: 0 },
    hour: { mode: 'single', value: 3 },
    day: defaultCronField(),
    month: defaultCronField(),
    weekday: defaultCronField(),
    year: defaultCronField(),
  }
}

export function defaultSchedule(): ScheduleSpec {
  return {
    kind: 'cron',
    cron: DEFAULT_CRON,
    seconds: '0',
    year: '*',
    timezone: '',
    interval_seconds: 0,
    run_at: '',
    start_at: '',
    end_at: '',
    time_window_start: '',
    time_window_end: '',
    delay_seconds: 0,
    jitter_seconds: 0,
    builder_state: { fields: defaultCronFields(), mode: 'easy', preset: 'daily_3am' },
  }
}

export function defaultConditions(): ConditionGroup {
  return { id: newId('g'), type: 'group', op: 'and', negate: false, children: [] }
}

export function defaultExecutionControl(): ExecutionControl {
  return {
    only_when_idle: false,
    only_when_empty: false,
    only_when_running: false,
    only_when_stopped: false,
    only_when_healthy: false,
    only_when_unhealthy: false,
    only_when_maintenance: false,
    skip_when_maintenance: false,
    if_already_running: 'skip',
    exclusive_group: '',
    max_runs_per_period: 0,
    period_seconds: 0,
    require_confirmation: false,
    require_user_approval: false,
    include_tags: [],
    exclude_tags: [],
  }
}

export function defaultTargets(serverId?: string): TargetSelector {
  return {
    mode: serverId ? 'single' : 'all',
    server_ids: serverId ? [serverId] : [],
    tags: [],
    status: [],
  }
}

export function defaultProfileConfig(serverId?: string): NormalizedProfileConfig {
  return {
    version: 2,
    schedule: defaultSchedule(),
    conditions: defaultConditions(),
    execution: defaultExecutionControl(),
    targets: defaultTargets(serverId),
  }
}

export function newConditionLeaf(category = 'host', kind = 'cpu_percent'): ConditionLeaf {
  return {
    id: newId('c'),
    type: 'leaf',
    category,
    kind,
    operator: 'ge',
    value: 0,
    duration_seconds: 0,
    within_seconds: 0,
    debounce_seconds: 0,
    cooldown_seconds: 0,
    occurrences: 0,
    occurrences_window_seconds: 0,
    edge: '',
    negate: false,
    target_server_id: '',
  }
}

export function newConditionGroup(op: 'and' | 'or' = 'and'): ConditionGroup {
  return { id: newId('g'), type: 'group', op, negate: false, children: [] }
}

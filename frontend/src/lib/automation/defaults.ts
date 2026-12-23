// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Default factory functions for automation triggers, conditions, and execution controls.
 * JA: オートメーションのトリガー、条件、および実行制御の既定値生成ファクトリ。
 */

import type {
  AutomationTrigger,
  ConditionGroup,
  ConditionLeaf,
  CronFieldSpec,
  CronFieldsState,
  EventSpec,
  ExecutionControl,
  NotificationCenterMode,
  ScheduleTrigger,
  TriggerType,
} from './types'
import { RECENT_EVENT_CATEGORY, STATE_CHANGED } from './types'

export const DEFAULT_CRON = '0 3 * * *'
export const DEFAULT_EVENT_WINDOW_SECONDS = 60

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

export function defaultSchedule(): ScheduleTrigger {
  return {
    type: 'schedule',
    kind: 'cron',
    cron: DEFAULT_CRON,
    seconds: '0',
    year: '*',
    timezone: '',
    // EN: Default to 60 seconds so numeric inputs render the standard initial interval cleanly as draft text.
    // JA: 入力欄に既定間隔をそのまま初期表示するため `interval_seconds` の初期値を 60 に設定する。
    interval_seconds: 60,
    run_at: '',
    jitter_seconds: 0,
    builder_state: { fields: defaultCronFields(), mode: 'easy', preset: 'daily_3am' },
  }
}

export function newEventSpec(kind = 'player.join', targetServerId = ''): EventSpec {
  return {
    id: newId('e'),
    kind,
    target_server_id: targetServerId,
    filter: null,
    cooldown_seconds: 0,
    condition: kind === STATE_CHANGED ? defaultConditions() : null,
    repeat_interval_seconds: 0,
  }
}

export function defaultTrigger(type: TriggerType, targetServerId = ''): AutomationTrigger {
  return type === 'event'
    ? { type: 'event', events: [newEventSpec('player.join', targetServerId)] }
    : defaultSchedule()
}

/**
 * EN: Initial display mode for new automations; events fire often, so only failures are shown.
 * JA: 新規作成時の表示モード初期値。イベントは発火頻度が高いため、失敗時のみ表示とする。
 */
export function defaultNotificationMode(type: TriggerType): NotificationCenterMode {
  return type === 'event' ? 'on_error' : 'always'
}

export function defaultConditions(): ConditionGroup {
  return newConditionGroup('and')
}

export function defaultExecutionControl(): ExecutionControl {
  return {
    start_at: '',
    end_at: '',
    delay_seconds: 0,
    if_already_running: 'skip',
    exclusive_group: '',
    max_runs_per_period: 0,
    period_seconds: 0,
    require_confirmation: false,
    include_tags: [],
    exclude_tags: [],
  }
}

export function newConditionLeaf(patch: Partial<ConditionLeaf> = {}): ConditionLeaf {
  return {
    id: newId('c'),
    type: 'leaf',
    category: 'player',
    kind: 'count',
    operator: 'ge',
    value: 1,
    value2: null,
    negate: false,
    target_server_id: '',
    duration_seconds: 0,
    debounce_seconds: 0,
    edge: '',
    timezone: '',
    within_seconds: 0,
    occurrences: 0,
    filter: null,
    ...patch,
  }
}

export function newRecentEventLeaf(kind: string, patch: Partial<ConditionLeaf> = {}): ConditionLeaf {
  return newConditionLeaf({
    category: RECENT_EVENT_CATEGORY,
    kind,
    operator: 'eq',
    value: null,
    within_seconds: DEFAULT_EVENT_WINDOW_SECONDS,
    ...patch,
  })
}

export function newConditionGroup(op: 'and' | 'or' = 'and'): ConditionGroup {
  return { id: newId('g'), type: 'group', op, negate: false, children: [] }
}

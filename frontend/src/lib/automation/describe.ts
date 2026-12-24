// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Natural language summary generator for automation rules, intervals, and execution policies.
 * JA: オートメーションルール、間隔実行、および実行制御を自然言語説明文へ変換する記述生成ヘルパー。
 */

import { formatIsoForDisplay, resolveEffectiveTimezone } from './datetimeLocal'
import {
  RECENT_EVENT_CATEGORY,
  STATE_CHANGED,
  type AutomationDefinitions,
  type AutomationTrigger,
  type ConditionKindDef,
  type ConditionLeaf,
  type ConditionNode,
  type EventFilter,
  type EventSpec,
  type ExecutionControl,
  type ScheduleTrigger,
} from './types'

type Translator = (key: string, params?: Record<string, string | number>) => string
type ServerRef = { id?: string; name?: string; display_name?: string }

/** EN: Writes seconds the way people say them: "5 min", "1 h 30 min". JA: 秒数を「5 分」「1 時間 30 分」のような読みやすい長さにする。 */
export function describeLength(t: Translator, seconds: number): string {
  const units: [string, number][] = [['day', 86400], ['hour', 3600], ['minute', 60], ['second', 1]]
  const parts: string[] = []
  let rest = Math.max(0, Math.round(seconds))
  for (const [unit, size] of units) {
    const count = Math.floor(rest / size)
    if (count > 0) parts.push(t(`automation.length.${unit}`, { count }))
    rest -= count * size
  }
  return parts.join(' ') || t('automation.length.second', { count: 0 })
}

const WEEKDAY_LABELS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']
const WEEKDAY_KEYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']

/**
 * EN: Configuration options for describeSchedule helper.
 * JA: describeScheduleヘルパーの構成オプション。
 */
export interface DescribeScheduleOptions {
  globalTimezone?: string
}

/**
 * EN: Describe what fires an automation: a schedule sentence, or registered events joined with "or".
 * JA: 発火のきっかけを、スケジュールの説明文または「または」で連結した登録イベントとして表す。
 */
export function describeTrigger(
  t: Translator,
  trigger: AutomationTrigger,
  options: DescribeScheduleOptions & { defs?: AutomationDefinitions; servers?: ServerRef[] } = {},
): string {
  if (trigger.type === 'schedule') return describeSchedule(t, trigger, options)
  return trigger.events
    .map((spec) => describeEvent(t, spec, options.defs, options.servers))
    .join(` ${t('automation.desc.join_or')} `)
}

function describeEvent(t: Translator, spec: EventSpec, defs?: AutomationDefinitions, servers?: ServerRef[]): string {
  if (spec.kind === STATE_CHANGED) {
    const body = describeConditions(t, spec.condition ?? undefined, defs, servers)
    return t('automation.desc.state_becomes', { body })
  }
  return withServer(t, withFilter(t, t(`automation.event.${spec.kind}`), spec.filter), spec.target_server_id, servers)
}

function withFilter(t: Translator, body: string, filter: EventFilter | null): string {
  if (!filter || filter.value === null || filter.value === undefined || filter.value === '') return body
  return t('automation.desc.event_filter', { body, op: operatorLabel(t, filter.operator), value: String(filter.value) })
}

function withServer(t: Translator, body: string, serverId: string, servers?: ServerRef[]): string {
  if (!serverId || !servers?.length) return body
  const matched = servers.find((s) => s.id === serverId)
  return t('automation.desc.leaf_server_prefix', {
    server: matched?.display_name || matched?.name || serverId,
    body,
  })
}

function operatorLabel(t: Translator, operator: string): string {
  const summaryKey = `automation.summary_op.${operator}`
  const summary = t(summaryKey)
  return summary && summary !== summaryKey ? summary : t(`automation.op.${operator}`)
}

export function describeSchedule(
  t: Translator,
  schedule: ScheduleTrigger,
  options: DescribeScheduleOptions = {},
): string {
  if (schedule.kind === 'manual') return t('automation.desc.schedule_manual')
  if (schedule.kind === 'once') {
    const effectiveTz = resolveEffectiveTimezone(schedule.timezone, options.globalTimezone)
    const at = schedule.run_at ? formatIsoForDisplay(schedule.run_at, effectiveTz) : '-'
    return t('automation.desc.schedule_once', { at })
  }
  if (schedule.kind === 'interval')
    return t('automation.desc.every', { length: describeLength(t, schedule.interval_seconds) })
  return describeCronSchedule(t, schedule)
}

function describeCronSchedule(t: Translator, schedule: ScheduleTrigger): string {
  const parts = (schedule.cron || '0 3 * * *').trim().split(/\s+/)
  while (parts.length < 5) parts.push('*')
  const [minute, hour, day, month, weekday] = parts
  const seconds = schedule.seconds || '0'

  const isAny = (v: string) => v === '*' || v === '?'
  const isWeekly = !isAny(weekday) && isAny(day) && isAny(month)
  const isMonthly = !isAny(day) && isAny(weekday)
  const isYearly = !isAny(month) && !isAny(day)
  const second = pad2(seconds === '*' ? '0' : seconds)
  const time = `${pad2(hour)}:${pad2(minute)}${second === '00' ? '' : `:${second}`}`

  if (isWeekly) {
    return t('automation.desc.weekly_at', {
      weekdays: humanWeekdays(t, weekday),
      time,
    })
  }
  if (isYearly) {
    return t('automation.desc.yearly_at', { month, day, time })
  }
  if (isMonthly) {
    return t('automation.desc.monthly_at', { day, time })
  }
  if (isAny(day) && isAny(month) && isAny(weekday)) {
    return t('automation.desc.daily_at', { time })
  }
  return t('automation.desc.cron_raw', { cron: parts.join(' ') })
}

function pad2(value: string | number): string {
  const s = String(value)
  if (s === '*') return '00'
  if (/^\d+$/.test(s)) return s.padStart(2, '0')
  return s
}

function humanWeekdays(t: Translator, expr: string): string {
  if (expr === '*' || expr === '?') return ''
  const tokens = expr.split(',').flatMap((tok) => {
    const tTok = tok.trim().toUpperCase()
    if (tTok.includes('-')) {
      const [a, b] = tTok.split('-').map((x) => weekdayIndex(x))
      const out: number[] = []
      for (let i = a; i <= b; i++) out.push(i % 7)
      return out
    }
    return [weekdayIndex(tTok)]
  })
  return Array.from(new Set(tokens))
    .filter((i) => i >= 0 && i <= 6)
    .map((i) => t(`automation.weekday.${WEEKDAY_KEYS[i]}`))
    .join('・')
}

function weekdayIndex(token: string): number {
  if (/^\d+$/.test(token)) return Number(token) % 7
  const idx = WEEKDAY_LABELS.indexOf(token.toUpperCase())
  return idx >= 0 ? idx : -1
}

export function describeConditions(
  t: Translator,
  node: ConditionNode | undefined,
  defs?: AutomationDefinitions,
  servers?: ServerRef[],
): string {
  if (!node) return t('automation.desc.no_conditions')
  if (node.type === 'group') {
    if (!node.children?.length) return t('automation.desc.no_conditions')
    const joiner = node.op === 'or' ? t('automation.desc.join_or') : t('automation.desc.join_and')
    const body = node.children
      .map((c) => describeConditions(t, c, defs, servers))
      .filter(Boolean)
      .join(` ${joiner} `)
    return node.negate ? t('automation.desc.not_wrap', { body }) : body
  }
  return describeLeaf(t, node, defs, servers)
}

function describeLeaf(
  t: Translator,
  leaf: ConditionLeaf,
  defs?: AutomationDefinitions,
  servers?: ServerRef[],
): string {
  if (leaf.category === RECENT_EVENT_CATEGORY) {
    const key = leaf.negate ? 'automation.desc.event_absent' : 'automation.desc.event_recent'
    let body = t(key, {
      event: withFilter(t, t(`automation.event.${leaf.kind}`), leaf.filter),
      length: describeLength(t, leaf.within_seconds || 60),
    })
    if (leaf.occurrences > 1) body = t('automation.desc.event_min_count', { body, count: leaf.occurrences })
    return withServer(t, body, leaf.target_server_id, servers)
  }

  const head = t(`automation.cond.${leaf.category}.${leaf.kind}`)
  const op = operatorLabel(t, leaf.operator)
  const kindDef = defs?.condition_kinds.find((k) => k.category === leaf.category && k.id === leaf.kind)
  const unit = kindDef?.unit || ''
  const valueType = kindDef?.value_type || 'string'
  const value = formatValue(t, leaf.value, valueType, kindDef)
  const value2 = formatValue(t, leaf.value2, valueType, kindDef)

  let body: string
  if ((leaf.operator === 'between' || leaf.operator === 'not_between') && value !== '' && value2 !== '') {
    body = t('automation.desc.leaf_op_range', { head, value: value + unit, value2: value2 + unit, op })
  } else if (value === '') {
    body = t('automation.desc.leaf_op', { head, op })
  } else {
    body = t('automation.desc.leaf_op_value', { head, value: value + unit, op })
  }
  if (leaf.duration_seconds > 0) {
    body = t('automation.desc.leaf_lasting', { body, length: describeLength(t, leaf.duration_seconds) })
  }
  if (leaf.edge) {
    body = t('automation.desc.leaf_edge', { body, edge: t(`automation.edge.${leaf.edge}`) })
  }
  if (leaf.negate) body = t('automation.desc.not_wrap', { body })
  return withServer(t, body, leaf.target_server_id, servers)
}

function formatValue(
  t: Translator,
  raw: any,
  valueType: string,
  kindDef?: ConditionKindDef,
): string {
  if (raw === undefined || raw === null || raw === '') return ''
  if (valueType === 'bool') {
    return String(raw) === 'true'
      ? t('automation.value.bool_true')
      : t('automation.value.bool_false')
  }
  if (valueType === 'enum' && kindDef) {
    const key = `automation.value.${kindDef.category}.${kindDef.id}.${raw}`
    const translated = t(key)
    if (translated && translated !== key) return translated
  }
  return String(raw)
}

/**
 * EN: Return localized natural language summary of execution control parameters.
 * JA: 実行制御パラメータのローカライズ済み自然言語サマリーを返す。
 */
export function describeExecution(
  t: Translator,
  exec: ExecutionControl,
  options: { includeServerTags?: boolean } = {},
): string[] {
  const includeServerTags = options.includeServerTags !== false
  const out: string[] = []
  if (exec.exclusive_group)
    out.push(t('automation.exec.exclusive_group_summary', { name: exec.exclusive_group }))
  if (exec.max_runs_per_period > 0 && exec.period_seconds > 0)
    out.push(
      t('automation.exec.max_runs', {
        count: exec.max_runs_per_period,
        period: describeLength(t, exec.period_seconds),
      }),
    )
  if (exec.require_confirmation) out.push(t('automation.exec.require_confirmation'))
  if (includeServerTags) {
    if (exec.include_tags && exec.include_tags.length > 0) {
      out.push(
        t('automation.exec.include_tags_summary', { tags: exec.include_tags.join(', ') }),
      )
    }
    if (exec.exclude_tags && exec.exclude_tags.length > 0) {
      out.push(
        t('automation.exec.exclude_tags_summary', { tags: exec.exclude_tags.join(', ') }),
      )
    }
  }
  return out
}

/**
 * EN: Return localized natural language description of an individual automation task.
 * JA: 個別オートメーションタスクのローカライズ済み自然言語説明サマリーを返す。
 */
export function describeTaskItem(
  t: Translator,
  task: { task_type: string; params?: Record<string, any>; server_id?: string | null },
): string {
  const taskType = task.task_type
  const params = task.params || {}

  if (taskType === 'clone_server') {
    const nameTpl = String(params.name_template || '{server_name} - Clone')
    const portModeKey = `automation.value.port_mode.${params.port_mode || 'inherit'}`
    const portMode = t(portModeKey)
    return t('automation.desc.task_clone_server', { name: nameTpl, port_mode: portMode })
  }

  if (taskType === 'world_reset') {
    const mode = params.mode === 'recreate' ? 'recreate' : 'terrain'
    const timing = params.timing === 'next_start' ? 'next_start' : 'scheduled'
    return t(`automation.desc.task_world_reset_${mode}_${timing}`)
  }

  const labelKey = `automation.task_label.${taskType}`
  const translated = t(labelKey)
  return translated && translated !== labelKey ? translated : taskType
}

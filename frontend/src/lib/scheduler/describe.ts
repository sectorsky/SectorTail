// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Natural language summary generator for scheduler rules, intervals, and execution policies.
 * JA: スケジューラルール、間隔実行、および実行制御を自然言語説明文へ変換する記述生成ヘルパー。
 */

import { formatIsoForDisplay, resolveEffectiveTimezone } from './datetimeLocal'
import type {
  ConditionGroup,
  ConditionKindDef,
  ConditionLeaf,
  ConditionNode,
  ExecutionControl,
  ScheduleSpec,
  SchedulerDefinitions,
} from './types'

type Translator = (key: string, params?: Record<string, string | number>) => string

const WEEKDAY_LABELS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']
const WEEKDAY_KEYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat']

/**
 * EN: Configuration options for describeSchedule helper.
 * JA: describeScheduleヘルパーの構成オプション。
 */
export interface DescribeScheduleOptions {
  globalTimezone?: string
}

export function describeSchedule(
  t: Translator,
  schedule: ScheduleSpec,
  options: DescribeScheduleOptions = {},
): string {
  if (schedule.kind === 'manual') return t('scheduler.desc.schedule_manual')
  if (schedule.kind === 'once') {
    const effectiveTz = resolveEffectiveTimezone(schedule.timezone, options.globalTimezone)
    const at = schedule.run_at ? formatIsoForDisplay(schedule.run_at, effectiveTz) : '-'
    return t('scheduler.desc.schedule_once', { at })
  }
  if (schedule.kind === 'interval')
    return t('scheduler.desc.schedule_interval', { seconds: schedule.interval_seconds })
  return describeCronSchedule(t, schedule)
}

function describeCronSchedule(t: Translator, schedule: ScheduleSpec): string {
  const parts = (schedule.cron || '0 3 * * *').trim().split(/\s+/)
  while (parts.length < 5) parts.push('*')
  const [minute, hour, day, month, weekday] = parts
  const seconds = schedule.seconds || '0'

  const isAny = (v: string) => v === '*' || v === '?'
  const isWeekly = !isAny(weekday) && isAny(day) && isAny(month)
  const isMonthly = !isAny(day) && isAny(weekday)
  const isYearly = !isAny(month) && !isAny(day)
  const time = `${pad2(hour)}:${pad2(minute)}:${pad2(seconds === '*' ? '0' : seconds)}`

  if (isWeekly) {
    return t('scheduler.desc.weekly_at', {
      weekdays: humanWeekdays(t, weekday),
      time,
    })
  }
  if (isYearly) {
    return t('scheduler.desc.yearly_at', { month, day, time })
  }
  if (isMonthly) {
    return t('scheduler.desc.monthly_at', { day, time })
  }
  if (isAny(day) && isAny(month) && isAny(weekday)) {
    return t('scheduler.desc.daily_at', { time })
  }
  return t('scheduler.desc.cron_raw', { cron: parts.join(' ') })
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
    .map((i) => t(`scheduler.weekday.${WEEKDAY_KEYS[i]}`))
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
  defs?: SchedulerDefinitions,
  servers?: Array<{ id?: string; name?: string; display_name?: string }>,
): string {
  if (!node) return t('scheduler.desc.no_conditions')
  if (isGroup(node)) {
    if (!node.children?.length) return t('scheduler.desc.no_conditions')
    const joiner = node.op === 'or' ? t('scheduler.desc.join_or') : t('scheduler.desc.join_and')
    const body = node.children
      .map((c) => describeConditions(t, c, defs, servers))
      .filter(Boolean)
      .join(` ${joiner} `)
    return node.negate ? t('scheduler.desc.not_wrap', { body }) : body
  }
  return describeLeaf(t, node, defs, servers)
}

function describeLeaf(
  t: Translator,
  leaf: ConditionLeaf,
  defs?: SchedulerDefinitions,
  servers?: Array<{ id?: string; name?: string; display_name?: string }>,
): string {
  // EN: Normalize legacy player.online_count alias onto canonical player.count key.
  // JA: 既存設定に含まれる player.online_count を正式キー player.count へ読み替えて翻訳する。
  const normalizedKind = leaf.category === 'player' && leaf.kind === 'online_count' ? 'count' : leaf.kind
  const head = t(`scheduler.cond.${leaf.category}.${normalizedKind}`)
  const summaryOpKey = `scheduler.summary_op.${leaf.operator}`
  const summaryOpVal = t(summaryOpKey)
  const op = summaryOpVal && summaryOpVal !== summaryOpKey ? summaryOpVal : t(`scheduler.op.${leaf.operator}`)
  const kindDef: ConditionKindDef | undefined = defs?.condition_kinds.find(
    (k) => k.category === leaf.category && k.id === normalizedKind,
  )
  const unit = kindDef?.unit || ''
  const valueType = (kindDef?.value_type as string) || 'string'
  const isEvent = valueType === 'event'

  let finalBody: string
  if (isEvent) {
    let body = t('scheduler.desc.leaf_event', { head })
    body = applyModifiers(t, leaf, body)
    finalBody = leaf.negate ? t('scheduler.desc.not_wrap', { body }) : body
  } else {
    const value = formatValue(t, leaf.value, valueType, kindDef)
    const value2 = formatValue(t, leaf.value2, valueType, kindDef)
    let body: string
    if (
      (leaf.operator === 'between' || leaf.operator === 'not_between') &&
      value !== '' &&
      value2 !== ''
    ) {
      body = t('scheduler.desc.leaf_op_range', {
        head,
        value: value + unit,
        value2: value2 + unit,
        op,
      })
    } else if (value === '') {
      body = t('scheduler.desc.leaf_op', { head, op })
    } else {
      body = t('scheduler.desc.leaf_op_value', {
        head,
        value: value + unit,
        op,
      })
    }
    body = applyModifiers(t, leaf, body)
    finalBody = leaf.negate ? t('scheduler.desc.not_wrap', { body }) : body
  }

  if (leaf.target_server_id && servers && servers.length > 0) {
    const matched = servers.find((s) => s.id === leaf.target_server_id)
    const serverLabel = matched?.display_name || matched?.name || leaf.target_server_id
    return t('scheduler.desc.leaf_server_prefix', { server: serverLabel, body: finalBody })
  }
  return finalBody
}

function applyModifiers(t: Translator, leaf: ConditionLeaf, body: string): string {
  if (leaf.duration_seconds && leaf.duration_seconds > 0) {
    body = t('scheduler.desc.leaf_duration', { body, seconds: leaf.duration_seconds })
  }
  if (leaf.occurrences && leaf.occurrences > 0) {
    body = t('scheduler.desc.leaf_occurrences', {
      body,
      count: leaf.occurrences,
      window: leaf.occurrences_window_seconds || 0,
    })
  }
  if (leaf.edge) {
    body = t('scheduler.desc.leaf_edge', { body, edge: t(`scheduler.edge.${leaf.edge}`) })
  }
  return body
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
      ? t('scheduler.value.bool_true')
      : t('scheduler.value.bool_false')
  }
  if (valueType === 'enum' && kindDef) {
    const key = `scheduler.value.${kindDef.category}.${kindDef.id}.${raw}`
    const translated = t(key)
    if (translated && translated !== key) return translated
  }
  return String(raw)
}

function isGroup(node: ConditionNode): node is ConditionGroup {
  return (node as any).type === 'group'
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
  if (exec.only_when_empty) out.push(t('scheduler.exec.only_when_empty'))
  if (exec.only_when_running) out.push(t('scheduler.exec.only_when_running'))
  if (exec.only_when_stopped) out.push(t('scheduler.exec.only_when_stopped'))
  if (exec.only_when_healthy) out.push(t('scheduler.exec.only_when_healthy'))
  if (exec.only_when_unhealthy) out.push(t('scheduler.exec.only_when_unhealthy'))
  if (exec.only_when_maintenance) out.push(t('scheduler.exec.only_when_maintenance'))
  if (exec.exclusive_group)
    out.push(t('scheduler.exec.exclusive_group_summary', { name: exec.exclusive_group }))
  if (exec.max_runs_per_period > 0 && exec.period_seconds > 0)
    out.push(
      t('scheduler.exec.max_runs', {
        count: exec.max_runs_per_period,
        period: exec.period_seconds,
      }),
    )
  if (exec.require_confirmation) out.push(t('scheduler.exec.require_confirmation'))
  if (includeServerTags) {
    if (exec.include_tags && exec.include_tags.length > 0) {
      out.push(
        t('scheduler.exec.include_tags_summary', { tags: exec.include_tags.join(', ') }),
      )
    }
    if (exec.exclude_tags && exec.exclude_tags.length > 0) {
      out.push(
        t('scheduler.exec.exclude_tags_summary', { tags: exec.exclude_tags.join(', ') }),
      )
    }
  }
  return out
}

/**
 * EN: Return localized natural language description of an individual scheduler task.
 * JA: 個別スケジューラタスクのローカライズ済み自然言語説明サマリーを返す。
 */
export function describeTaskItem(
  t: Translator,
  task: { task_type: string; params?: Record<string, any>; server_id?: string | null },
): string {
  const taskType = task.task_type
  const params = task.params || {}

  if (taskType === 'clone_server') {
    const nameTpl = String(params.name_template || '{server_name} - Clone')
    const portModeKey = `scheduler.value.port_mode.${params.port_mode || 'inherit'}`
    const portMode = t(portModeKey)
    return t('scheduler.desc.task_clone_server', { name: nameTpl, port_mode: portMode })
  }

  const labelKey = `scheduler.task_label.${taskType}`
  const translated = t(labelKey)
  return translated && translated !== labelKey ? translated : taskType
}

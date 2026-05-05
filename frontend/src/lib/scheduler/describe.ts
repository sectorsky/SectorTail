/**
 * 自然言語サマリ (フロントエンド表示用) を生成するヘルパー。
 *
 * 表記はハードコードせず、 i18n キーから組み立てる。
 * 詳細プレビュー (次回実行予定など) はバックエンドの /scheduler/preview を用いる。
 */
import type {
  ConditionGroup,
  ConditionLeaf,
  ConditionNode,
  ExecutionControl,
  ScheduleSpec,
} from './types'

type Translator = (key: string, params?: Record<string, string | number>) => string

const WEEKDAY_LABELS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT']

export function describeSchedule(t: Translator, schedule: ScheduleSpec): string {
  if (schedule.kind === 'manual') return t('scheduler.desc.schedule_manual')
  if (schedule.kind === 'once')
    return t('scheduler.desc.schedule_once', { at: schedule.run_at || '-' })
  if (schedule.kind === 'interval')
    return t('scheduler.desc.schedule_interval', { seconds: schedule.interval_seconds })
  // cron — 詳細を分解して説明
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
      weekdays: humanWeekdays(weekday),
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

function humanWeekdays(expr: string): string {
  if (expr === '*' || expr === '?') return ''
  const tokens = expr.split(',').flatMap((tok) => {
    const t = tok.trim().toUpperCase()
    if (t.includes('-')) {
      const [a, b] = t.split('-').map((x) => weekdayIndex(x))
      const out: number[] = []
      for (let i = a; i <= b; i++) out.push(i % 7)
      return out
    }
    return [weekdayIndex(t)]
  })
  return Array.from(new Set(tokens))
    .filter((i) => i >= 0 && i <= 6)
    .map((i) => WEEKDAY_LABELS[i])
    .join('・')
}

function weekdayIndex(token: string): number {
  if (/^\d+$/.test(token)) return Number(token) % 7
  const idx = WEEKDAY_LABELS.indexOf(token.toUpperCase())
  return idx >= 0 ? idx : -1
}

export function describeConditions(t: Translator, node: ConditionNode | undefined): string {
  if (!node) return t('scheduler.desc.no_conditions')
  if (isGroup(node)) {
    if (!node.children?.length) return t('scheduler.desc.no_conditions')
    const joiner = node.op === 'or' ? t('scheduler.desc.join_or') : t('scheduler.desc.join_and')
    const body = node.children.map((c) => describeConditions(t, c)).filter(Boolean).join(` ${joiner} `)
    return node.negate ? t('scheduler.desc.not_wrap', { body }) : body
  }
  return describeLeaf(t, node)
}

function describeLeaf(t: Translator, leaf: ConditionLeaf): string {
  const head = t(`scheduler.cond.${leaf.category}.${leaf.kind}`)
  const op = t(`scheduler.op.${leaf.operator}`)
  const value =
    leaf.value === undefined || leaf.value === null || leaf.value === '' ? '' : String(leaf.value)
  let body = value ? t('scheduler.desc.leaf_op_value', { head, op, value }) : t('scheduler.desc.leaf_op', { head, op })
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
  return leaf.negate ? t('scheduler.desc.not_wrap', { body }) : body
}

function isGroup(node: ConditionNode): node is ConditionGroup {
  return (node as any).type === 'group'
}

export function describeExecution(t: Translator, exec: ExecutionControl): string[] {
  const out: string[] = []
  if (exec.only_when_idle) out.push(t('scheduler.exec.only_when_idle'))
  if (exec.only_when_empty) out.push(t('scheduler.exec.only_when_empty'))
  if (exec.only_when_running) out.push(t('scheduler.exec.only_when_running'))
  if (exec.only_when_stopped) out.push(t('scheduler.exec.only_when_stopped'))
  if (exec.only_when_healthy) out.push(t('scheduler.exec.only_when_healthy'))
  if (exec.only_when_unhealthy) out.push(t('scheduler.exec.only_when_unhealthy'))
  if (exec.only_when_maintenance) out.push(t('scheduler.exec.only_when_maintenance'))
  if (exec.skip_when_maintenance) out.push(t('scheduler.exec.skip_when_maintenance'))
  if (exec.exclusive_group)
    out.push(t('scheduler.exec.exclusive_group', { name: exec.exclusive_group }))
  if (exec.max_runs_per_period > 0 && exec.period_seconds > 0)
    out.push(
      t('scheduler.exec.max_runs', {
        count: exec.max_runs_per_period,
        period: exec.period_seconds,
      }),
    )
  if (exec.require_confirmation) out.push(t('scheduler.exec.require_confirmation'))
  if (exec.require_user_approval) out.push(t('scheduler.exec.require_user_approval'))
  return out
}

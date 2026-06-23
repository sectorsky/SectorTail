/**
 * 自然言語サマリ (フロントエンド表示用) を生成するヘルパー。
 *
 * 表記はハードコードせず、 i18n キーから組み立てる。
 *
 * [今回修正]
 *  ・describeExecution に options.includeServerTags を追加。
 *    サーバー単位スケジューラでは include_tags / exclude_tags を UI で
 *    隠す方針のため、自然文サマリ側でも該当行を抑制する。
 *  ・既存呼び出し (options 未指定) は従来どおり全て出力するため後方互換。
 *
 * [1回のみ日時ズレ修正]
 *  ・describeSchedule の once ケースで、保存値の ISO をそのまま表示すると
 *    UTC 表示に見えて誤解を負うため、対象 TZ の壁時計に整形して表示する。
 *    options.globalTimezone を渡すと schedule.timezone が空のときのフォールバック
 *    に使う。未指定のときはより互換的に 'Asia/Tokyo' に倒す。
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

/**
 * describeSchedule のオプション。
 * globalTimezone を渡すと、 once の自然文表示に使うタイムゾーンを
 * schedule.timezone が空のときのフォールバックとして使用する。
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

export function describeConditions(
  t: Translator,
  node: ConditionNode | undefined,
  defs?: SchedulerDefinitions,
): string {
  if (!node) return t('scheduler.desc.no_conditions')
  if (isGroup(node)) {
    if (!node.children?.length) return t('scheduler.desc.no_conditions')
    const joiner = node.op === 'or' ? t('scheduler.desc.join_or') : t('scheduler.desc.join_and')
    const body = node.children
      .map((c) => describeConditions(t, c, defs))
      .filter(Boolean)
      .join(` ${joiner} `)
    return node.negate ? t('scheduler.desc.not_wrap', { body }) : body
  }
  return describeLeaf(t, node, defs)
}

function describeLeaf(t: Translator, leaf: ConditionLeaf, defs?: SchedulerDefinitions): string {
  const head = t(`scheduler.cond.${leaf.category}.${leaf.kind}`)
  const op = t(`scheduler.op.${leaf.operator}`)
  const kindDef: ConditionKindDef | undefined = defs?.condition_kinds.find(
    (k) => k.category === leaf.category && k.id === leaf.kind,
  )
  const unit = kindDef?.unit || ''
  const valueType = (kindDef?.value_type as string) || 'string'
  const isEvent = valueType === 'event'

  if (isEvent) {
    let body = t('scheduler.desc.leaf_event', { head })
    body = applyModifiers(t, leaf, body)
    return leaf.negate ? t('scheduler.desc.not_wrap', { body }) : body
  }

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
  return leaf.negate ? t('scheduler.desc.not_wrap', { body }) : body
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
 * 実行制御の自然文サマリを返す。
 *
 * options.includeServerTags=false にすると include_tags / exclude_tags 行を
 * 出力しない (サーバー単位スケジューラでは UI 側で非表示にするため整合させる)。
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

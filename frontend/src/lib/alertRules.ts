// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shape of a notification rule and the plain sentence that describes it.
 * JA: 通知ルールの形と、その内容を表す 1 文。
 */
import { describeLength } from '@/lib/automation/describe'

type Translate = (key: string, params?: Record<string, string | number>) => string

export interface AlertRuleFormData {
  server_id: string | null
  name: string
  metric: string
  operator: string
  threshold: number
  unit: string
  severity: string
  duration_seconds: number
  recover_threshold: number | null
  cooldown_seconds: number
  renotify_interval_seconds: number
  max_notifications: number
  channels: string[]
  schedule_config: { enabled: boolean; start_minute: number | null; end_minute: number | null; weekdays: number[] | null }
  action_config: { action: string }
  is_enabled: boolean
}

export interface AlertRuleItem extends AlertRuleFormData {
  id: string
  silenced_until?: string | null
}

export const ALERT_METRICS = [
  'cpu_percent', 'memory_mb', 'tps', 'mspt', 'player_count', 'disk_free_mb', 'uptime_percent', 'collection_delay_ms', 'missing_rate_percent',
] as const
export const ALERT_SEVERITIES = ['info', 'warning', 'critical'] as const

const METRIC_UNITS: Record<string, string> = {
  cpu_percent: '%', memory_mb: 'MB', mspt: 'ms', disk_free_mb: 'MB', uptime_percent: '%', collection_delay_ms: 'ms', missing_rate_percent: '%',
}

export const isAnomalyOperator = (operator: string): boolean => operator === 'anomaly_zscore' || operator === 'anomaly_spike'

export function resolveAlertUnit(metric: string, operator: string): string {
  if (operator === 'anomaly_zscore') return 'σ'
  if (operator === 'anomaly_spike') return '%'
  return METRIC_UNITS[metric] ?? ''
}

export function describeAlertRule(t: Translate, rule: Pick<AlertRuleFormData, 'metric' | 'operator' | 'threshold' | 'duration_seconds'>): string {
  const unit = resolveAlertUnit(rule.metric, rule.operator)
  const condition = t(`alerts.sentence_${rule.operator}`, {
    metric: t(`alerts.metric_${rule.metric}`),
    value: `${rule.threshold}${unit && unit !== '%' ? ' ' : ''}${unit}`,
  })
  return rule.duration_seconds > 0
    ? t('alerts.sentence_for', { condition, length: describeLength(t, rule.duration_seconds) })
    : t('alerts.sentence_now', { condition })
}

const DAY_MINUTES = 1440

/**
 * EN: Rules store the active hours in UTC, while people think in their own time zone. These convert between the two.
 * JA: ルールは時間帯を UTC で保存するが、利用者は自分のタイムゾーンの時刻で考える。その間の変換を行う。
 */
export function utcMinuteToLocalTime(minute: number | null, offset: number): string {
  if (minute === null) return ''
  const local = (((minute + offset) % DAY_MINUTES) + DAY_MINUTES) % DAY_MINUTES
  return `${String(Math.floor(local / 60)).padStart(2, '0')}:${String(local % 60).padStart(2, '0')}`
}

export function localTimeToUtcMinute(value: string, offset: number): number | null {
  const match = value.match(/^(\d{1,2}):(\d{2})/)
  if (!match) return null
  return (((Number(match[1]) * 60 + Number(match[2]) - offset) % DAY_MINUTES) + DAY_MINUTES) % DAY_MINUTES
}

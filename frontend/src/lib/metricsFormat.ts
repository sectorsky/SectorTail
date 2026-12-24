// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Formatting utilities for metrics values, uptime durations, rate limits, and chart labels.
 * JA: メトリクス数値、稼働継続時間、レート制限値、および軸ラベルの共通フォーマッタ。
 */

export function formatPercent(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${Math.max(0, Math.min(100, v)).toFixed(1)}%`
}

export function formatMb(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${Math.round(v)}MB`
}

export function formatKbps(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return v >= 1024 ? `${(v / 1024).toFixed(1)}MB/s` : `${v.toFixed(0)}KB/s`
}

export function formatTps(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return v.toFixed(2)
}

export function formatMs(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${v.toFixed(1)}ms`
}

export function formatCount(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return String(Math.round(v))
}

/**
 * EN: Format second duration into human-readable day/hour/minute representation.
 * JA: 秒数を日数、時間、分単位の可読文字列へフォーマットする。
 */
export function formatDuration(
  seconds: number | null | undefined,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  let rest = Math.max(0, Math.floor(seconds))
  const parts: string[] = []
  const units: Array<[number, string]> = [
    [86400, t('analytics.dur_day')],
    [3600, t('analytics.dur_hour')],
    [60, t('analytics.dur_min')],
    [1, t('analytics.dur_sec')],
  ]
  for (const [sec, label] of units) {
    if (rest >= sec || (sec === 1 && parts.length === 0)) {
      const n = Math.floor(rest / sec)
      rest -= n * sec
      if (n > 0 || (sec === 1 && parts.length === 0)) parts.push(`${n}${label}`)
    }
  }
  return parts.slice(0, 3).join(' ')
}

// ──  単位 (unit) ベースのフォーマッタ ────────────────
// 系列・ヒートマップ・比較で単位をキーに安全にフォーマットする。
// CPU% / MB / 人数 / TPS / ms を誤った軸で比較しないための共通土台。

export type MetricUnit = 'percent' | 'mb' | 'count' | 'tps' | 'ms' | 'kbps'

export function formatByUnit(v: number | null | undefined, unit: MetricUnit): string {
  if (v == null || !Number.isFinite(v)) return ''
  switch (unit) {
    case 'percent': return formatPercent(v)
    case 'mb': return formatMb(v)
    case 'count': return formatCount(v)
    case 'tps': return formatTps(v)
    case 'ms': return formatMs(v)
    case 'kbps': return formatKbps(v)
    default: return String(v)
  }
}

/**
 * EN: Unit display label mapping for chart axes and legends.
 * JA: グラフ軸および凡例向けの単位表示ラベルマッピング。
 */
export const UNIT_LABEL_KEY: Record<MetricUnit, string> = {
  percent: 'analytics.unit_percent',
  mb: 'analytics.unit_mb',
  count: 'analytics.unit_count',
  tps: 'analytics.unit_tps',
  ms: 'analytics.unit_ms',
  kbps: 'analytics.unit_kbps',
}

/** EN: Short form for axis labels, without needless decimals. JA: 目盛り用の短い表記。不要な小数は付けない。 */
export function formatAxisValue(v: number, unit: MetricUnit): string {
  if (!Number.isFinite(v)) return ''
  const short = (value: number) => String(Math.round(value * 10) / 10)
  switch (unit) {
    case 'percent': return `${short(v)}%`
    case 'mb': return v >= 1024 ? `${short(v / 1024)}GB` : `${Math.round(v)}MB`
    case 'ms': return `${short(v)}ms`
    case 'kbps': return formatKbps(v)
    default: return short(v)
  }
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side cron expression validation, parsing, and GUI field builder utilities.
 * JA: フロントエンド側Cron式の妥当性検証、構文解析、およびGUIフィールドビルダー関数群。
 */

import type { CronFieldSpec, CronFieldsState } from './types'

const DAY_NAMES: Record<string, number> = {
  SUN: 0, MON: 1, TUE: 2, WED: 3, THU: 4, FRI: 5, SAT: 6,
}

export function parseCronToFields(cronExpr: string, seconds = '0', year = '*'): CronFieldsState {
  const parts = (cronExpr || '0 3 * * *').trim().split(/\s+/)
  while (parts.length < 5) parts.push('*')
  const [minute, hour, day, month, weekday] = parts
  return {
    second: parseField(seconds, false),
    minute: parseField(minute, false),
    hour: parseField(hour, false),
    day: parseField(day, false, true),
    month: parseField(month, false),
    weekday: parseField(weekday, true),
    year: parseField(year, false),
  }
}

export function buildCronFromFields(fields: CronFieldsState): { cron: string; seconds: string; year: string } {
  const second = buildField(fields.second, '0')
  const minute = buildField(fields.minute, '0')
  const hour = buildField(fields.hour, '3')
  const day = buildField(fields.day, '*')
  const month = buildField(fields.month, '*')
  const weekday = buildField(fields.weekday, '*')
  const year = buildField(fields.year, '*')
  return { cron: `${minute} ${hour} ${day} ${month} ${weekday}`, seconds: second, year }
}

export function validateCronSyntax(expr: string): { ok: boolean; reason?: string } {
  if (!expr || !expr.trim()) return { ok: false, reason: 'empty' }
  const parts = expr.trim().split(/\s+/)
  if (parts.length !== 5 && parts.length !== 6) return { ok: false, reason: 'field_count' }
  // 各フィールドが許容文字のみで構成されているか軽くチェック
  const ok = parts.every((p) => /^[\d*,\-/?LWlw]+$|^[A-Za-z]{3}(-[A-Za-z]{3})?(,[A-Za-z]{3})*$|^\*$|^\?$/.test(p))
  return ok ? { ok: true } : { ok: false, reason: 'invalid_chars' }
}

function parseField(expr: string, dayNames: boolean, allowSpecial = false): CronFieldSpec {
  const e = (expr || '*').trim()
  if (e === '*' || e === '?') return { mode: 'any' }
  if (allowSpecial && /^[Ll][Ww]?$/.test(e)) return { mode: 'raw', expr: e }
  if (e.includes('/')) {
    const [head, step] = e.split('/')
    const stepN = Number(step)
    if (Number.isFinite(stepN)) {
      const startN = head === '*' || head === '' ? 0 : Number(head)
      if (Number.isFinite(startN)) return { mode: 'step', start: startN, step: stepN }
    }
    return { mode: 'raw', expr: e }
  }
  if (e.includes(',')) {
    try {
      const values = e.split(',').map((v) => parseToken(v, dayNames))
      return { mode: 'list', values }
    } catch {
      return { mode: 'raw', expr: e }
    }
  }
  if (e.includes('-')) {
    try {
      const [a, b] = e.split('-')
      return { mode: 'range', start: parseToken(a, dayNames), end: parseToken(b, dayNames) }
    } catch {
      return { mode: 'raw', expr: e }
    }
  }
  try {
    return { mode: 'single', value: parseToken(e, dayNames) }
  } catch {
    return { mode: 'raw', expr: e }
  }
}

function parseToken(token: string, dayNames: boolean): number {
  const t = (token || '').trim().toUpperCase()
  if (dayNames && t in DAY_NAMES) return DAY_NAMES[t]
  const n = Number(t)
  if (!Number.isFinite(n)) throw new Error(`bad token: ${token}`)
  return n
}

function buildField(spec: CronFieldSpec | undefined, fallback: string): string {
  if (!spec) return fallback
  if (spec.mode === 'any') return '*'
  if (spec.mode === 'single') return String(spec.value ?? 0)
  if (spec.mode === 'list') return (spec.values ?? []).map((v) => String(v)).join(',') || fallback
  if (spec.mode === 'range') return `${spec.start ?? 0}-${spec.end ?? 0}`
  if (spec.mode === 'step') {
    const head = !spec.start || spec.start === 0 ? '*' : String(spec.start)
    return `${head}/${spec.step ?? 1}`
  }
  if (spec.mode === 'raw') return spec.expr || fallback
  return fallback
}

/**
 * EN: Field display label mapping for cron builder component.
 * JA: Cronビルダーコンポーネント向けのフィールド表示ラベルマッピング。
 */
export function fieldHumanText(spec: CronFieldSpec | undefined, dayNames = false): string {
  if (!spec || spec.mode === 'any') return '*'
  if (spec.mode === 'single') return dayNames ? dayName(spec.value ?? 0) : String(spec.value ?? 0)
  if (spec.mode === 'list')
    return (spec.values ?? []).map((v) => (dayNames ? dayName(v) : String(v))).join(', ')
  if (spec.mode === 'range') {
    const a = dayNames ? dayName(spec.start ?? 0) : String(spec.start ?? 0)
    const b = dayNames ? dayName(spec.end ?? 0) : String(spec.end ?? 0)
    return `${a}-${b}`
  }
  if (spec.mode === 'step') return `${spec.start ?? 0}/${spec.step ?? 1}`
  return spec.expr || '*'
}

function dayName(idx: number): string {
  return ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][((idx % 7) + 7) % 7]
}

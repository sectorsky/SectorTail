// @vitest-environment node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Verifies that condition summaries read as natural sentences with the shipped English and Japanese dictionaries.
 * JA: 同梱の日英辞書を使い、条件の要約が自然な文になることを検証する。
 */

import fs from 'node:fs'
import path from 'node:path'

import { describe, expect, it } from 'vitest'

import { describeConditions, describeTrigger, type AutomationTrigger, type ConditionGroup } from '@/lib/automation'

function translator(lang: string) {
  const dictionary = JSON.parse(fs.readFileSync(path.join(process.cwd(), '..', 'data', 'lang', `${lang}.json`), 'utf8'))
  return (key: string, params: Record<string, unknown> = {}) => {
    const text = key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], dictionary)
    if (typeof text !== 'string') return key
    return text.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? ''))
  }
}

function summary(lang: string, operator: string, value: unknown, value2: unknown = null): string {
  const leaf = { id: 'c', type: 'leaf', category: 'host', kind: 'cpu_percent', operator, value, value2, target_server_id: '' }
  const group = { id: 'g', type: 'group', op: 'and', negate: false, children: [leaf] } as unknown as ConditionGroup
  return describeConditions(translator(lang) as Parameters<typeof describeConditions>[0], group)
}

describe('automation condition summaries', () => {
  it('puts the operator before the value in English', () => {
    expect(summary('en_US', 'lt', 80)).toBe('CPU usage is less than 80')
    expect(summary('en_US', 'between', 20, 80)).toBe('CPU usage is between 20 and 80')
    expect(summary('en_US', 'exists', null)).toBe('CPU usage exists')
  })

  it('does not double the particle in Japanese', () => {
    expect(summary('ja_JP', 'ge', 90)).toBe('CPU 使用率が 90 以上')
    expect(summary('ja_JP', 'exists', null)).toBe('CPU 使用率が存在する')
  })

  it('writes times and lengths the way people say them', () => {
    const schedule = (values: object) => ({ type: 'schedule', kind: 'cron', cron: '0 4 * * *', seconds: '0', ...values }) as unknown as AutomationTrigger
    const text = (lang: string, trigger: AutomationTrigger) => describeTrigger(translator(lang) as Parameters<typeof describeTrigger>[0], trigger)
    expect(text('ja_JP', schedule({}))).toBe('毎日 04:00')
    expect(text('ja_JP', schedule({ kind: 'interval', interval_seconds: 1800 }))).toBe('30 分ごと')
    expect(text('en_US', schedule({ kind: 'interval', interval_seconds: 5400 }))).toBe('Every 1 h 30 min')
  })
})

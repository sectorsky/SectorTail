// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that hours stored in UTC are shown and saved on the reader's clock, and that rules read as sentences.
 * JA: UTC で保存される時刻を利用者の時計に合わせて表示・保存することと、通知ルールが文として読めることを検証する。
 */
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { describeAlertRule, localTimeToUtcMinute, utcMinuteToLocalTime } from '@/lib/alertRules'
import { timeTicks } from '@/lib/chartTicks'
import { utcHourToLocal, utcOffsetMinutes } from '@/lib/datetimeTz'

// EN: Read at run time: the Docker image type-checks this file without the dictionaries next to it.
// JA: 実行時に読み込む。Docker イメージのビルドでは、辞書がない状態でこのファイルも型検査される。
const ja: unknown = JSON.parse(fs.readFileSync(path.join(process.cwd(), '..', 'data', 'lang', 'ja_JP.json'), 'utf8'))

const t = (key: string, params: Record<string, string | number> = {}) => {
  const text = key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown>)?.[part], ja)
  return String(text ?? key).replace(/\{(\w+)\}/g, (_match, name: string) => String(params[name]))
}

describe('active hours of a rule', () => {
  it.each([540, -480, 345, 0])('come back unchanged at an offset of %i minutes', (offset) => {
    for (const time of ['00:00', '08:45', '23:59']) expect(utcMinuteToLocalTime(localTimeToUtcMinute(time, offset), offset)).toBe(time)
  })
  it('cross midnight in either direction, and stay empty when unset', () => {
    expect(localTimeToUtcMinute('01:00', 540)).toBe(16 * 60)
    expect(utcMinuteToLocalTime(60, -480)).toBe('17:00')
    expect(localTimeToUtcMinute('', 540)).toBeNull()
    expect(utcMinuteToLocalTime(null, 540)).toBe('')
  })
})

it('describes a rule in one sentence', () => {
  const rule = { metric: 'cpu_percent', operator: 'ge', threshold: 90, duration_seconds: 300 }
  expect(describeAlertRule(t, rule)).toMatch(/^CPU.*が 90% 以上の状態が 5 ?分続いたら知らせます。$/)
  expect(describeAlertRule(t, { ...rule, metric: 'mspt', duration_seconds: 0 })).toContain('90 ms')
})

describe('time axis', () => {
  it('puts ticks on round local hours, also in zones with a half-hour offset', () => {
    const start = Date.parse('2026-12-24T03:07:00Z')
    const end = start + 24 * 3_600_000
    const localHours = (offset: number) => timeTicks(start, end, offset).map((tick) => ((tick / 60_000 + offset) % 1440) / 60)
    expect(localHours(540)).toEqual([18, 0, 6, 12])
    expect(localHours(330)).toEqual([12, 18, 0, 6])
  })
  it('never exceeds the requested number and copes with a single point', () => {
    for (const days of [0.01, 1, 9, 45, 400]) expect(timeTicks(0, days * 86_400_000, 540).length).toBeLessThanOrEqual(6)
    expect(timeTicks(1000, 1000, 540)).toEqual([1000])
  })
})

it('writes a UTC hour on the clock of the time zone', () => {
  expect(utcHourToLocal(11, 'Asia/Tokyo')).toBe('20:00')
  expect(utcHourToLocal(20, 'Asia/Kolkata')).toBe('01:30')
  expect(utcOffsetMinutes('America/New_York', new Date('2026-07-01T00:00:00Z'))).toBe(-240)
  expect(utcOffsetMinutes('America/New_York', new Date('2026-12-01T00:00:00Z'))).toBe(-300)
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that a level stated in a log line outranks words in its text, and that audit dates follow the shown clock.
 * JA: ログの行に明記されたレベルを本文の言葉より優先することと、監査ログの日付が画面の時刻に合うことを検証する。
 */
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/contexts/SettingsContext', () => ({ useAppSettings: () => ({ timezone: 'Asia/Tokyo' }) }))
vi.mock('@/lib/api', () => ({ auditApi: {}, adminLogsApi: {} }))

import { matchesAdminLogLevel } from '@/hooks/useAdminLogs'
import { dayBoundary } from '@/hooks/useAuditLogs'
import { getLogLineColorClass, getStatedLogLevel, LOG_LEVEL_TEXT_CLS } from '@/lib/logClassifier'

describe('stated log level', () => {
  const quiet = '2026-12-24 18:28:16,088 [DEBUG] uvicorn.error: connection is CLOSED'
  it('ignores "error" inside a logger name', () => {
    expect(getStatedLogLevel(quiet)).toBe('DEBUG')
    expect(getLogLineColorClass(quiet)).toBe(LOG_LEVEL_TEXT_CLS.DEBUG)
    expect(matchesAdminLogLevel(quiet, 'ERROR')).toBe(false)
    expect(matchesAdminLogLevel(quiet, 'DEBUG')).toBe(true)
  })
  it('reads the level of Minecraft lines, and still colors lines that state none', () => {
    expect(getStatedLogLevel('[17:51:10] [Server thread/WARN]: Can\'t keep up!')).toBe('WARN')
    expect(getStatedLogLevel('[17:51:10] [Server thread/INFO] [minecraft/MinecraftServer]: hinata joined the game')).toBe('INFO')
    expect(getLogLineColorClass('[17:51:10] [Server thread/INFO]: hinata joined the game')).toContain('emerald')
    expect(getStatedLogLevel('java.lang.IllegalStateException: ERROR while saving')).toBeNull()
    expect(getLogLineColorClass('java.lang.IllegalStateException: ERROR while saving')).toBe(LOG_LEVEL_TEXT_CLS.ERROR)
  })
})

it('turns a chosen day into its first and last moment on the shown clock', () => {
  expect(dayBoundary('2026-12-24', 'Asia/Tokyo', 'start')).toBe('2026-12-23T15:00:00.000Z')
  expect(dayBoundary('2026-12-24', 'Asia/Tokyo', 'end')).toBe('2026-12-24T14:59:59.999Z')
  expect(dayBoundary('2026-03-08', 'America/New_York', 'end')).toBe('2026-03-09T03:59:59.999Z')
  expect(dayBoundary('', 'Asia/Tokyo', 'start')).toBeUndefined()
})

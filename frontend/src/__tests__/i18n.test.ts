// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests for i18n decoding, placeholder interpolation, error extraction, and fallback symmetry.
 * JA: `i18n:` メッセージ復元、変数補間、エラーメッセージ抽出、および日英フォールバック辞書対称性の単体テスト。
 */
import { afterEach, describe, expect, it } from 'vitest'
import { BUILTIN_FALLBACK_EN, BUILTIN_FALLBACK_JA, type LangData } from '@/contexts/i18nFallbacks'
import {
  LocalizedApiError,
  extractErrorMessage,
  formatUptime,
  langToBcp47,
  registerActiveTranslator,
  translateI18nText,
  translateKeySafe,
} from '@/lib/utils'

function flattenLeafKeys(obj: LangData, prefix = ''): string[] {
  const keys: string[] = []
  for (const [k, v] of Object.entries(obj)) {
    const dotted = prefix ? `${prefix}.${k}` : k
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...flattenLeafKeys(v, dotted))
    } else {
      keys.push(dotted)
    }
  }
  return keys.sort()
}

describe('i18n utilities & fallback dictionaries', () => {
  afterEach(() => {
    registerActiveTranslator(null)
  })

  it('keeps BUILTIN_FALLBACK_JA and BUILTIN_FALLBACK_EN keys synchronized', () => {
    const jaKeys = flattenLeafKeys(BUILTIN_FALLBACK_JA)
    const enKeys = flattenLeafKeys(BUILTIN_FALLBACK_EN)
    expect(jaKeys).toEqual(enKeys)
    expect(jaKeys.length).toBeGreaterThan(100)
  })

  it('decodes backend i18n:<key>?param=val payloads with interpolation and fallback', () => {
    const mockT = (key: string, params?: Record<string, string | number>) => {
      if (key === 'auth.permission_required') {
        return `Missing permission: ${params?.key ?? ''}`
      }
      return key
    }

    expect(translateI18nText('i18n:auth.permission_required?key=server.start', mockT)).toBe(
      'Missing permission: server.start',
    )
    expect(translateI18nText('plain text message', mockT)).toBe('plain text message')
    expect(translateI18nText(null, mockT, 'fallback text')).toBe('fallback text')
    expect(translateI18nText('i18n:unknown.missing.key', mockT, 'safe fallback')).toBe(
      'safe fallback',
    )
  })

  it('extracts structured API errors consistently across Axios and LocalizedApiError inputs', () => {
    const mockT = (key: string, params?: Record<string, string | number>) =>
      `${key}:${JSON.stringify(params ?? {})}`

    expect(
      extractErrorMessage(
        { response: { data: { detail: 'i18n:auth.permission_required?key=roles.write' } } },
        'fallback',
        mockT,
      ),
    ).toContain('auth.permission_required')

    expect(
      extractErrorMessage(
        { response: { data: { detail: [{ msg: 'Field required' }, { msg: 'Invalid port' }] } } },
        'fallback',
      ),
    ).toBe('Field required, Invalid port')

    expect(extractErrorMessage(new LocalizedApiError('i18n:common.error'), 'fallback')).toBeTruthy()
    expect(extractErrorMessage({}, 'fallback')).toBe('fallback')
  })

  it('normalizes BCP 47 locale tags and formats uptime strings cleanly', () => {
    expect(langToBcp47('ja_JP')).toBe('ja-JP')
    expect(langToBcp47('en_US')).toBe('en-US')
    expect(langToBcp47('invalid@@@locale')).toBe('ja-JP')

    const mockT = (key: string, params?: Record<string, string | number>) =>
      `${key}(${Object.entries(params ?? {})
        .map(([k, v]) => `${k}=${v}`)
        .join(',')})`
    expect(formatUptime(90060, mockT)).toBe('uptime.days_hours(d=1,h=1)')
    expect(formatUptime(3900, mockT)).toBe('uptime.hours_mins(h=1,m=5)')
    expect(formatUptime(120, mockT)).toBe('uptime.mins(m=2)')
  })

  it('uses registered active translator and safe fallback lookup without leaking raw keys', () => {
    const activeDict: Record<string, string> = {
      'sftp.disabled': 'SFTP server is disabled (custom pack)',
      'backup.destination.typeLabels.webdav': 'WebDAV (Active)',
    }
    registerActiveTranslator((k) => activeDict[k] ?? k)

    expect(translateI18nText('i18n:sftp.disabled')).toBe('SFTP server is disabled (custom pack)')
    expect(
      extractErrorMessage({ response: { data: { detail: 'i18n:sftp.disabled' } } }, 'fallback'),
    ).toBe('SFTP server is disabled (custom pack)')
    expect(extractErrorMessage(new Error('i18n:sftp.disabled'), 'fallback')).toBe(
      'SFTP server is disabled (custom pack)',
    )
    expect(
      extractErrorMessage(
        { response: { data: { detail: { i18n_key: 'sftp.disabled', fallback: 'Backup' } } } },
        'fallback',
      ),
    ).toBe('SFTP server is disabled (custom pack)')

    expect(translateKeySafe((k) => activeDict[k] ?? k, 'backup.destination.typeLabels.webdav', 'WebDAV')).toBe(
      'WebDAV (Active)',
    )
    expect(translateKeySafe((k) => k, 'missing.enum.key', 'Readable Default')).toBe('Readable Default')
  })
})

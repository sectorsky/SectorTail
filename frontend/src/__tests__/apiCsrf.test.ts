// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying credentialed Axios requests, Double-Submit CSRF headers,
 *     one-shot X-Reauth-Token injection, trailing-slash normalization, and cookie cleanup.
 * JA: Cookie 資格情報送信、Double-Submit CSRF ヘッダー付与、使い捨て X-Reauth-Token 注入、
 *     トレーリングスラッシュ正規化、および Cookie 削除を検証する API クライアント単体テスト。
 */
import Cookies from 'js-cookie'
import { afterEach, describe, expect, it } from 'vitest'
import api, {
  CSRF_COOKIE_NAME,
  CSRF_HEADER_NAME,
  buildCsrfHeaders,
  clearAuthCookie,
  getCsrfToken,
} from '@/lib/api'
import { setReauthToken } from '@/lib/reauth'

describe('api CSRF & auth client', () => {
  afterEach(() => {
    clearAuthCookie()
  })

  it('enables withCredentials for HttpOnly cookie authentication', () => {
    expect(api.defaults.withCredentials).toBe(true)
  })

  it('attaches X-CSRF-Token only on state-changing HTTP methods', () => {
    Cookies.set(CSRF_COOKIE_NAME, 'csrf-secret-value', { path: '/' })
    expect(getCsrfToken()).toBe('csrf-secret-value')

    const getHeaders = buildCsrfHeaders('GET', { Accept: 'application/json' })
    expect(getHeaders[CSRF_HEADER_NAME]).toBeUndefined()
    expect(getHeaders.Accept).toBe('application/json')

    for (const method of ['POST', 'PUT', 'PATCH', 'DELETE']) {
      const unsafe = buildCsrfHeaders(method)
      expect(unsafe[CSRF_HEADER_NAME]).toBe('csrf-secret-value')
    }
  })

  it('injects CSRF and consumes one-shot X-Reauth-Token cleanly in request interceptor', async () => {
    Cookies.set(CSRF_COOKIE_NAME, 'csrf-token-123', { path: '/' })
    setReauthToken('reauth-once-456')

    const captured: Array<{
      url?: string
      method?: string
      headers: Record<string, any>
      skipErrorLog?: boolean
      cookieStr: string
    }> = []

    const res = await api.post(
      '/servers/srv-1/',
      { ok: true },
      {
        headers: { 'X-Skip-Error-Log': 'true' },
        adapter: async (config) => {
          const headers = { ...config.headers }
          captured.push({
            url: config.url,
            method: config.method,
            headers,
            skipErrorLog: config.skipErrorLog,
            cookieStr: document.cookie,
          })
          return {
            data: { accepted: true },
            status: 200,
            statusText: 'OK',
            headers: {},
            config,
          }
        },
      },
    )

    expect(res.data).toEqual({ accepted: true })
    expect(captured).toHaveLength(1)
    expect(captured[0].url).toBe('/servers/srv-1')
    expect(captured[0].skipErrorLog).toBe(true)
    expect(captured[0].headers['X-Skip-Error-Log']).toBeUndefined()
    expect(captured[0].headers[CSRF_HEADER_NAME]).toBe('csrf-token-123')
    expect(captured[0].headers['X-Reauth-Token']).toBe('reauth-once-456')
    expect(document.cookie).not.toMatch(/(?:^|;\s*)token=/)

    const capturedSecond: Array<Record<string, any>> = []
    await api.post(
      '/servers/srv-1',
      { ok: true },
      {
        adapter: async (config) => {
          capturedSecond.push({ ...config.headers })
          return {
            data: {},
            status: 200,
            statusText: 'OK',
            headers: {},
            config,
          }
        },
      },
    )
    expect(capturedSecond[0]['X-Reauth-Token']).toBeUndefined()
  })
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying Next.js /api/* rewrite target resolution follows NEXT_PUBLIC_API_URL > APP_PORT > 11443
 *     and never reads process.env.PORT (which run-next.js binds to FRONTEND_PORT).
 * JA: Next.js の /api/* リライト転送先が NEXT_PUBLIC_API_URL > APP_PORT > 11443 の順で解決され、
 *     run-next.js が設定する FRONTEND_PORT 用 PORT 環境変数を誤参照しないことを検証する単体テスト。
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const TRACKED_ENV_KEYS = ['NEXT_PUBLIC_API_URL', 'PORT', 'APP_PORT'] as const

describe('next.config.js /api/* rewrite precedence', () => {
  const savedEnv: Partial<Record<(typeof TRACKED_ENV_KEYS)[number], string | undefined>> = {}

  beforeEach(() => {
    for (const key of TRACKED_ENV_KEYS) {
      savedEnv[key] = process.env[key]
      // EN: Set empty string rather than delete so dotenv({ override: false }) in next.config.js cannot re-inject host .env.
      // JA: next.config.js 内の dotenv({ override: false }) がローカル .env を再注入しないよう空文字を設定して隔離する。
      process.env[key] = ''
    }
    vi.resetModules()
  })

  afterEach(() => {
    for (const key of TRACKED_ENV_KEYS) {
      const orig = savedEnv[key]
      if (orig === undefined) {
        delete process.env[key]
      } else {
        process.env[key] = orig
      }
    }
    vi.resetModules()
  })

  async function loadDestination(): Promise<string> {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const configFactory = require('../../next.config.js') as () => Promise<{
      rewrites: () => Promise<Array<{ source: string; destination: string }>>
    }>
    const cfg = await configFactory()
    const rules = await cfg.rewrites()
    expect(rules.length).toBeGreaterThan(0)
    expect(rules[0].source).toBe('/api/:path*')
    return rules[0].destination
  }

  it('prefers NEXT_PUBLIC_API_URL and strips trailing slashes', async () => {
    process.env.NEXT_PUBLIC_API_URL = 'https://api.example.com///'
    process.env.PORT = '3001'
    process.env.APP_PORT = '12443'
    expect(await loadDestination()).toBe('https://api.example.com/api/:path*')
  })

  it('ignores frontend PORT=3001 set by run-next.js and routes to APP_PORT or default 11443', async () => {
    process.env.PORT = '3001'
    process.env.APP_PORT = '12443'
    expect(await loadDestination()).toBe('http://localhost:12443/api/:path*')

    process.env.APP_PORT = ''
    expect(await loadDestination()).toBe('http://localhost:11443/api/:path*')
  })

  it('falls back to port 11443 when unset or given invalid APP_PORT values', async () => {
    expect(await loadDestination()).toBe('http://localhost:11443/api/:path*')

    process.env.APP_PORT = 'not-a-port'
    expect(await loadDestination()).toBe('http://localhost:11443/api/:path*')

    process.env.APP_PORT = '70000'
    expect(await loadDestination()).toBe('http://localhost:11443/api/:path*')
  })
})

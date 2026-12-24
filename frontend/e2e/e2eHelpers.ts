// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared Playwright E2E helpers for browser error tracking, raw i18n leak checks,
 *     Next.js 404 detection, and mocked demo server API responses.
 * JA: Playwright E2E テスト共通ヘルパー（ブラウザエラー監視、未翻訳 i18n キー検出、
 *     Next.js 404 画面検出、およびモック用デモサーバー API 応答）。
 */
import { expect, type Locator, type Page } from '@playwright/test'

/**
 * EN: Attach browser console, uncaught pageerror, and HTTP 5xx listeners to enforce zero runtime failures.
 * JA: コンソールエラー・未捕捉例外・HTTP 5xx 応答を監視し、テスト終了時にゼロ件であることを検証する。
 */
export function trackBrowserErrors(page: Page): {
  setExpectPasswordGate403: (enabled: boolean) => void
  assertNoErrors: () => void
} {
  const errors: string[] = []
  let expectPasswordGate403 = false
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text()
      // Ignore Chromium built-in notice for expected unauthenticated 401 probe on /api/auth/me.
      if (text.includes('status of 401')) return
      if (
        expectPasswordGate403 &&
        (text.includes('status of 403') || text.includes('password_change_required'))
      ) {
        return
      }
      errors.push(`console.error: ${text}`)
    }
  })
  page.on('pageerror', (err) => {
    errors.push(`pageerror: ${err.message}`)
  })
  page.on('response', (res) => {
    if (res.status() >= 500) {
      errors.push(`http ${res.status()}: ${res.url()}`)
    }
  })
  return {
    setExpectPasswordGate403: (enabled: boolean) => {
      expectPasswordGate403 = enabled
    },
    assertNoErrors: () => {
      expect(errors, `Unexpected browser errors:\n${errors.join('\n')}`).toEqual([])
    },
  }
}

/**
 * EN: Assert that no raw `i18n:` translation keys are exposed in visible page text.
 * JA: 画面上に未翻訳の `i18n:` 生キーが露出していないことを検証する。
 */
export async function assertNoRawI18nKeys(page: Page): Promise<void> {
  const rawMatches = await page.evaluate(() => {
    const text = document.body?.innerText || ''
    return text.match(/\bi18n:[A-Za-z0-9_.-]+/g) ?? []
  })
  expect(rawMatches, `Raw i18n keys leaked into UI: ${rawMatches.join(', ')}`).toEqual([])
}

/**
 * EN: Assert that the rendered page matches the expected URL, shows application content,
 *     and is not Next.js's default 404 error page.
 * JA: 描画されたページが期待 URL に一致し、Next.js 標準 404 画面ではなくアプリ本文が表示されていることを検証する。
 */
export async function assertRenderedWithoutNext404(
  page: Page,
  expectedPath: string | RegExp,
  contextLabel: string,
): Promise<void> {
  await expect(page, `${contextLabel}: unexpected URL`).toHaveURL(expectedPath, { timeout: 20_000 })
  await expect(
    page.locator('main, [role="main"], h1, h2').first(),
    `${contextLabel}: missing main content container`,
  ).toBeVisible({ timeout: 15_000 })
  const bodyText = await page.evaluate(() => document.body?.innerText || '')
  expect(bodyText, `${contextLabel}: rendered Next.js 404 page`).not.toMatch(
    /This page could not be found/i,
  )
  await assertNoRawI18nKeys(page)
}

/**
 * EN: Sign in with a rotated password, skip the optional MFA prompt, and wait for the dashboard.
 * JA: 変更済みパスワードでログインし、任意の MFA 登録を見送ってダッシュボードの表示を待つ。
 */
export async function signInAndSkipMfa(page: Page, username: string, password: string): Promise<void> {
  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
  await page.locator('input[autocomplete="username"]').fill(username)
  await page.locator('input[autocomplete="current-password"]').fill(password)
  await page.locator('form button[type="submit"]').click()
  await page.getByRole('button', { name: /Skip for now|今は設定しない/i }).click({ timeout: 20_000 })
  await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
  // EN: Close the setup guide where it opens, so it does not cover the screens under test.
  // JA: 「はじめの案内」が開く条件のときは閉じ、テスト対象の画面を覆わないようにする。
  const guideExpected = await page.evaluate(async () => {
    const read = (path: string) => fetch(path).then((response) => response.json())
    const [servers, user] = await Promise.all([read('/api/servers'), read('/api/auth/me')])
    return servers.length === 0 && !user.ui_preferences.dismissed_guides.includes('setup')
  })
  if (guideExpected) await setupGuide(page).getByRole('button', { name: /^(Later|あとで)$/ }).click({ timeout: 20_000 })
}

/**
 * EN: A service worker answers requests itself, which hides them from the mocks, and can stall the next navigation
 *     while it activates. Leaving its registration pending keeps it out of mocked tests; the other tests cover it.
 * JA: Service Worker は自分で通信に応答するため、モックが効かなくなり、有効化の途中では次の画面遷移が止まることも
 *     ある。モックを使うテストでは登録を完了させないことで動作させない。実際の動作は他のテストで検証する。
 */
async function keepServiceWorkerOut(page: Page): Promise<void> {
  await page.context().addInitScript(() => {
    if (navigator.serviceWorker) navigator.serviceWorker.register = () => new Promise(() => {})
  })
}

export function setupGuide(page: Page): Locator {
  return page.getByRole('dialog', { name: /Welcome to SectorTail|SectorTail へようこそ/ })
}

/**
 * EN: Answer the requests made while creating a server without downloading anything, and record what was sent.
 * JA: サーバー作成中の通信に、ダウンロードを行わずに応答し、送信された内容を記録する。
 */
export async function mockServerCreation(page: Page): Promise<Record<'server' | 'backup' | 'automation', unknown>> {
  const sent: Record<'server' | 'backup' | 'automation', unknown> = { server: null, backup: null, automation: null }
  await keepServiceWorkerOut(page)
  const json = (body: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
  await page.route(/\/api\/servers\/[a-z-]+-(?:versions|builds)(?:\?|$)/, (route) => {
    const builds = route.request().url().includes('-builds')
    return route.fulfill(json(builds ? { builds: [{ build: 7, channel: 'STABLE' }], latest: 7 } : { versions: ['1.21.4'], stable_versions: ['1.21.4'] }))
  })
  await page.route(/\/api\/servers\/download-preview/, (route) => route.fulfill(json({})))
  await page.route(/\/api\/servers\/?(?:\?|$)/, (route) => {
    if (route.request().method() !== 'POST') return route.fallback()
    sent.server = route.request().postDataJSON()
    return route.fulfill(json({ id: 'e2e-new', name: 'First World', display_name: '' }))
  })
  await page.route(/\/api\/servers\/e2e-new$/, (route) => route.fulfill(json({ id: 'e2e-new', jar_ready: true })))
  await page.route(/\/api\/backup\/e2e-new\/profiles/, (route) => {
    if (route.request().method() === 'GET') return route.fulfill(json([]))
    sent.backup = route.request().postDataJSON()
    return route.fulfill(json({ id: 'e2e-profile' }))
  })
  await page.route(/\/api\/automations\/?\?server_id=e2e-new/, (route) => {
    sent.automation = route.request().postDataJSON()
    return route.fulfill(json({ id: 'e2e-automation' }))
  })
  return sent
}

/**
 * EN: Register browser-context route mocks for the synthetic `e2e-demo` server so dynamic
 *     `/servers/e2e-demo/*` pages render cleanly without missing-server HTTP 404 API errors.
 * JA: 動的 `/servers/e2e-demo/*` ルート検証時に API 404 を起こさないよう、
 *     合成デモサーバー `e2e-demo` 向けのブラウザコンテキストモックを登録する。
 */
export async function mockE2eDemoServerApis(page: Page): Promise<void> {
  const demoServer = {
    id: 'e2e-demo',
    name: 'e2e-demo',
    display_name: 'E2E Demo Paper',
    server_type: 'paper',
    mc_version: '1.21.4',
    status: 'stopped',
    port: 25565,
    jar_ready: true,
    memory_min: 1024,
    memory_max: 2048,
    min_mem: '1G',
    max_mem: '2G',
    auto_start: false,
    auto_restart: false,
    tags: [],
  }

  await keepServiceWorkerOut(page)

  await page.context().route(/\/api\/servers\/?(?:\?|$)/, (route) =>
    route.request().method() === 'GET'
      ? route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([demoServer]) })
      : route.fallback(),
  )

  const demoGroup = {
    id: 'e2e-group', name: 'E2E Group', revision: 1, ready_timeout_seconds: 600, server_ids: ['e2e-demo'],
    has_hidden_servers: false, can_edit: true, run: null, automations: { total: 0, enabled: 0, can_edit: true },
  }
  await page.context().route(/\/api\/server-groups$/, (route) =>
    route.request().method() === 'GET'
      ? route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([demoGroup]) })
      : route.fallback(),
  )
  await page.context().route(/\/api\/automations(?:\/confirmations|\/executions)?\?(?:.*&)?group_id=e2e-group/, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  )

  await page.context().route(/\/api\/console\/e2e-demo\//, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(route.request().url().includes('ws-ticket') ? { ticket: '' } : { logs: [] }),
    }),
  )

  await page.context().route(/\/api\/alerts\/incidents\/e2e-incident/, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        incident: {
          id: 'e2e-incident',
          server_id: 'e2e-demo',
          server_name: 'E2E Demo Paper',
          metric: 'tps',
          severity: 'warning',
          status: 'resolved',
          fired_at: '2026-01-01T00:00:00Z',
          resolved_at: '2026-01-01T00:10:00Z',
          fire_value: 12,
          resolve_value: 20,
          notify_count: 1,
        },
        entries: [],
      }),
    }),
  )

  await page.context().route(/\/api\/servers\/e2e-demo(?:[/?#]|$)/, (route) => {
    const pathname = new URL(route.request().url()).pathname
    if (pathname.endsWith('/mods')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ mods: [], mod_dir: 'plugins' }),
      })
    }
    if (pathname.endsWith('/mods/updates')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ updates: {} }),
      })
    }
    if (pathname.endsWith('/datapacks')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          supported: true,
          unsupported_reason: null,
          level_name: 'world',
          datapacks_dir: 'world/datapacks',
          server_running: false,
          items: [],
        }),
      })
    }
    if (pathname.endsWith('/status')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'stopped', online_players: 0, max_players: 20, uptime_seconds: 0 }),
      })
    }
    if (pathname.endsWith('/logs/files') || pathname.endsWith('/logs')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ files: [], lines: [], total_lines: 0, filename: '' }),
      })
    }
    if (pathname.endsWith('/files')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ path: '', entries: [], items: [] }),
      })
    }
    if (pathname.endsWith('/properties')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ properties: {}, exists: false }),
      })
    }
    if (pathname.endsWith('/e2e-demo')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(demoServer),
      })
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
  })

  await page.context().route(/\/api\/(?:players|backups|metrics|files)\/e2e-demo(?:[/?#]|$)/, (route) => {
    const pathname = new URL(route.request().url()).pathname
    if (pathname.includes('/players/')) {
      if (pathname.endsWith('/online')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ online: [], count: 0, max_players: 20, source: 'stopped' }),
        })
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ players: [], items: [], entries: [], total: 0 }),
      })
    }
    if (pathname.includes('/backups/')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ backups: [], profiles: [], items: [] }),
      })
    }
    if (pathname.includes('/files/')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], base: '' }),
      })
    }
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ samples: [], items: [], server_id: 'e2e-demo' }),
    })
  })
}

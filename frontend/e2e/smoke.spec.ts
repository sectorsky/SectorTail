// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Playwright browser smoke tests verifying auth routing, About modal OSS compliance,
 *     bootstrap password rotation gate, dashboard load, and responsive viewports.
 * JA: 認証リダイレクト、About モーダルと OSS ライセンス表示、初期パスワード変更強制、
 *     ダッシュボード遷移、およびレスポンシブ表示を検証する Playwright スモークテスト。
 */
import { expect, test } from '@playwright/test'
import {
  assertNoRawI18nKeys,
  assertRenderedWithoutNext404,
  mockE2eDemoServerApis,
  signInAndSkipMfa,
  trackBrowserErrors,
} from './e2eHelpers'

const INITIAL_PASSWORD = process.env.E2E_INITIAL_PASSWORD || ''
const ROTATED_PASSWORD = 'SectorTailE2E!2026'

test.describe.serial('SectorTail critical browser smoke flow', () => {
  test('redirects unauthenticated /dashboard visit cleanly to / login and shows Passkey button', async ({ page }) => {
    const tracker = trackBrowserErrors(page)

    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' })
    await expect(page).toHaveURL(/\/(\?next=.*)?$/, { timeout: 20_000 })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
    await expect(page.locator('input[autocomplete="current-password"]')).toBeVisible()
    // EN: Chromium treats 127.0.0.1 as a secure context so the Passkey login button renders automatically.
    // JA: Chromium は 127.0.0.1 をセキュアコンテキストとして扱うため Passkey ログインボタンが表示される。
    await expect(page.getByRole('button', { name: /Sign in with Passkey|パスキーでログイン/i })).toBeVisible({
      timeout: 15_000,
    })

    tracker.assertNoErrors()
  })

  test('renders AboutAppModal legal notices and OSS package tabs before login', async ({ page }) => {
    const tracker = trackBrowserErrors(page)

    await page.goto('/', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /About this app|このアプリについて/i }).click()

    await expect(page.getByText('SectorSky', { exact: false }).first()).toBeVisible()
    await expect(page.getByText('GPL-3.0-or-later')).toBeVisible()
    await expect(page.getByText(/NOT AN OFFICIAL MINECRAFT|Mojang/i).first()).toBeVisible()

    await page.getByRole('button', { name: /Frontend \(Node\.js\)|フロントエンド/i }).click()
    await expect(page.getByText(/next@|react@|axios@/i).first()).toBeVisible({ timeout: 15_000 })

    await page.getByRole('button', { name: /Backend \(Python\)|バックエンド/i }).click()
    await expect(page.getByText(/fastapi|uvicorn|pydantic/i).first()).toBeVisible({ timeout: 15_000 })

    await page.keyboard.press('Escape')
    tracker.assertNoErrors()
  })

  test('enforces bootstrap password change on /security before unlocking /dashboard and checks responsive layout', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)

    // Verify mobile login viewport overflow prior to authentication.
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
    const loginOverflow = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }))
    expect(loginOverflow.scrollWidth).toBeLessThanOrEqual(loginOverflow.innerWidth)

    await page.setViewportSize({ width: 1440, height: 900 })
    await page.locator('input[autocomplete="username"]').fill('admin')
    await page.locator('input[autocomplete="current-password"]').fill(INITIAL_PASSWORD)
    await page.locator('form button[type="submit"]').click()

    // Bootstrap account with must_change_password=true is locked to /security until password rotation completes.
    await expect(page).toHaveURL(/\/security$/, { timeout: 20_000 })
    await expect(page.locator('input[autocomplete="current-password"]')).toBeVisible({ timeout: 15_000 })
    await expect(page.locator('input[autocomplete="new-password"]').first()).toBeVisible()

    // Attempted direct navigation to /dashboard while password change is pending redirects back to /security.
    tracker.setExpectPasswordGate403(true)
    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' })
    await expect(page).toHaveURL(/\/security$/, { timeout: 20_000 })
    await page.waitForLoadState('networkidle')
    tracker.setExpectPasswordGate403(false)

    await page.locator('input[autocomplete="current-password"]').fill(INITIAL_PASSWORD)
    await page.locator('input[autocomplete="new-password"]').nth(0).fill(ROTATED_PASSWORD)
    await page.locator('input[autocomplete="new-password"]').nth(1).fill(ROTATED_PASSWORD)
    await page.locator('form button[type="submit"]').click()

    // Wait for password rotation request and user state refresh to unlock navigation.
    await expect(page.getByText('Password Change Required')).toHaveCount(0, { timeout: 15_000 })

    await page.goto('/dashboard', { waitUntil: 'networkidle' })
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })

    // Log out, re-authenticate to reach the optional MFA enrollment prompt, skip it, and confirm session stays on /dashboard.
    await page.getByRole('button', { name: /Logout|ログアウト/i }).click()
    await expect(page).toHaveURL(/\/$/, { timeout: 20_000 })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })

    await page.locator('input[autocomplete="username"]').fill('admin')
    await page.locator('input[autocomplete="current-password"]').fill(ROTATED_PASSWORD)
    await page.locator('form button[type="submit"]').click()

    const skipMfaButton = page.getByRole('button', { name: /Skip for now|今は設定しない/i })
    await expect(skipMfaButton).toBeVisible({ timeout: 20_000 })

    // EN: Record shared realtime /api/events/ws handshakes opened once the unlocked dashboard loads.
    // JA: ダッシュボード解放後に確立される共有イベント WebSocket (/api/events/ws) 接続を監視する。
    const openedEventSockets: string[] = []
    page.on('websocket', (ws) => {
      if (ws.url().includes('/api/events/ws')) {
        openedEventSockets.push(ws.url())
      }
    })

    await skipMfaButton.click()

    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await page.waitForLoadState('networkidle')
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 15_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })

    await page.reload({ waitUntil: 'networkidle' })
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })
    await expect.poll(() => openedEventSockets.length, { timeout: 15_000 }).toBeGreaterThan(0)
    await assertNoRawI18nKeys(page)

    // EN: Verify /security renders Passkeys card and /admin/security renders WebAuthn & SSO provider settings cleanly.
    // JA: /security の Passkeys カードおよび /admin/security の WebAuthn・SSO プロバイダ設定が正常描画されることを検証する。
    await page.goto('/security', { waitUntil: 'networkidle' })
    await expect(page.getByText(/Passkeys \/ WebAuthn/i).first()).toBeVisible({ timeout: 15_000 })
    await assertNoRawI18nKeys(page)

    await page.goto('/admin/security', { waitUntil: 'networkidle' })
    await expect(page.getByText(/Passkeys \/ WebAuthn Settings|パスキー \/ WebAuthn 設定/i).first()).toBeVisible({
      timeout: 15_000,
    })
    await expect(page.getByText(/SSO \/ OIDC Login Providers|SSO \/ OIDC ログインプロバイダ/i).first()).toBeVisible({
      timeout: 15_000,
    })
    await assertNoRawI18nKeys(page)

    // EN: Verify /admin/network renders Gateway Diagnostics, Tunnel Binaries, and Tunnel Endpoints cleanly.
    // JA: /admin/network 画面にゲートウェイ診断・バイナリ管理・トンネル一覧が正常描画されることを検証する。
    await page.goto('/admin/network', { waitUntil: 'networkidle' })
    await expect(page.getByText(/Gateway & Port Diagnostics|ゲートウェイ.*ポート診断/i).first()).toBeVisible({
      timeout: 15_000,
    })
    await expect(page.getByText(/Tunnel Binaries|トンネルバイナリ/i).first()).toBeVisible({ timeout: 15_000 })
    await expect(page.getByText(/Managed Tunnel Endpoints|マネージドトンネル一覧/i).first()).toBeVisible({
      timeout: 15_000,
    })
    await assertNoRawI18nKeys(page)

    // EN: Verify /admin/settings Integrations tab disables SFTP Restart when SFTP is disabled and renders no raw i18n keys.
    // JA: /admin/settings の外部連携タブで SFTP 無効時に再起動ボタンが無効化され、生キーが露出しないことを検証する。
    await page.goto('/admin/settings', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Integrations|外部連携/i }).first().click()
    const sftpRestartBtn = page.getByRole('button', { name: /Restart|再起動/i }).last()
    await expect(sftpRestartBtn).toBeDisabled({ timeout: 10_000 })
    await assertNoRawI18nKeys(page)

    // EN: Verify /admin/logs renders localized server category tab, process source guide, and no raw admin_logs.* keys.
    // JA: /admin/logs 画面で cat_server が正しく翻訳され、出力元ガイドが表示されることを検証する。
    await page.goto('/admin/logs', { waitUntil: 'networkidle' })
    await expect(page.getByRole('button', { name: /Frontend Server \(server\)|フロントエンド サーバー \(server\)/i })).toBeVisible({
      timeout: 15_000,
    })
    await expect(page.getByText(/sectortail-backend/).first()).toBeVisible({ timeout: 15_000 })
    await expect(page.getByText(/sectortail-frontend/).first()).toBeVisible({ timeout: 15_000 })
    const logsText = await page.evaluate(() => document.body?.innerText || '')
    expect(logsText).not.toContain('admin_logs.cat_server')
    await assertNoRawI18nKeys(page)

    // Check zero horizontal overflow at desktop (1440x900) and mobile (390x844) viewports.
    for (const vp of [
      { width: 1440, height: 900 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(vp)
      const overflow = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }))
      expect(overflow.scrollWidth).toBeLessThanOrEqual(overflow.innerWidth)
    }

    tracker.assertNoErrors()
  })
})

test.describe('SectorTail mods catalogs & datapacks tab smoke flow', () => {
  test('renders Hangar/SpigotMC providers and dedicated Datapacks tab on /servers/[id]/mods', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)

    // EN: Intercept Service Worker script via browser context so no-fetch /sw.js prevents SW interception of mocked API calls.
    // JA: ブラウザコンテキストレベルで /sw.js を無害化し、モック対象 API 通信が Service Worker に横取りされないようにする。
    await mockE2eDemoServerApis(page)

    await page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
    await page.locator('input[autocomplete="username"]').fill('admin')
    await page.locator('input[autocomplete="current-password"]').fill(ROTATED_PASSWORD)
    await page.locator('form button[type="submit"]').click()

    const skipMfaButton = page.getByRole('button', { name: /Skip for now|今は設定しない/i })
    await expect(skipMfaButton).toBeVisible({ timeout: 20_000 })
    await skipMfaButton.click()
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })

    await page.goto('/servers/e2e-demo/mods', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Find & Add Mods|MOD を検索・追加/i }).click()
    for (const providerName of ['Modrinth', 'CurseForge', 'Hangar', 'SpigotMC']) {
      await expect(page.getByRole('button', { name: providerName, exact: true })).toBeVisible({ timeout: 10_000 })
    }
    await page.locator('.fixed.inset-0.z-50 .border-b button').last().click()
    await expect(page.locator('.fixed.inset-0.z-50')).toHaveCount(0, { timeout: 10_000 })

    await page.getByRole('button', { name: /Datapacks|データパック/i }).click()
    await expect(page.getByText(/No datapacks installed in this world yet|このワールドにはデータパックがありません/i)).toBeVisible({
      timeout: 10_000,
    })
    await expect(page.getByRole('button', { name: /Upload \(\.zip\)|アップロード \(\.zip\)/i })).toBeVisible()
    await assertNoRawI18nKeys(page)

    tracker.assertNoErrors()
  })

  test('verifies client-side navigation and direct reload return 200 without Next.js 404 across core and admin routes', async ({
    page,
  }) => {
    test.setTimeout(180_000)
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)

    await mockE2eDemoServerApis(page)
    await page.setViewportSize({ width: 1440, height: 900 })

    await page.goto('/', { waitUntil: 'domcontentloaded' })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
    await page.locator('input[autocomplete="username"]').fill('admin')
    await page.locator('input[autocomplete="current-password"]').fill(ROTATED_PASSWORD)
    await page.locator('form button[type="submit"]').click()

    const skipMfaButton = page.getByRole('button', { name: /Skip for now|今は設定しない/i })
    await expect(skipMfaButton).toBeVisible({ timeout: 20_000 })
    await skipMfaButton.click()
    await assertRenderedWithoutNext404(page, /\/dashboard$/, 'post-login /dashboard')

    // EN: 1) Verify client-side navigation via rendered sidebar links.
    // JA: 1) サイドバーリンクのクリックによるクライアントサイド遷移を検証する。
    const clientNavTargets = [
      '/servers',
      '/files',
      '/analytics',
      '/alerts',
      '/admin/logs',
      '/admin/update',
    ]
    for (const targetPath of clientNavTargets) {
      const link = page.locator(`aside a[href="${targetPath}"], nav a[href="${targetPath}"]`).first()
      await expect(link, `sidebar link missing for ${targetPath}`).toBeVisible({ timeout: 10_000 })
      await link.click()
      await page.waitForLoadState('networkidle')
      await assertRenderedWithoutNext404(
        page,
        new RegExp(`${targetPath.replace(/\//g, '\\/')}(?:\\?.*)?$`),
        `client nav ${targetPath}`,
      )
    }

    // EN: 2) Verify direct URL visits return HTTP 200 without Next.js 404 across static and dynamic routes.
    // JA: 2) 静的・動的ルートへの直接 URL アクセスで HTTP 200 かつ Next.js 404 非表示であることを検証する。
    const directRoutes = [
      '/dashboard',
      '/servers',
      '/files',
      '/analytics',
      '/alerts',
      '/alerts/incidents',
      '/notifications',
      '/security',
      '/admin/logs',
      '/admin/audit',
      '/admin/users',
      '/admin/roles',
      '/admin/groups',
      '/admin/delegation',
      '/admin/java',
      '/admin/network',
      '/admin/automation',
      '/admin/automation/test',
      '/admin/security',
      '/admin/settings',
      '/admin/update',
      '/support',
      '/contributors',
      '/servers/e2e-demo',
      '/servers/e2e-demo/logs',
      '/servers/e2e-demo/files',
      '/servers/e2e-demo/backup',
      '/servers/e2e-demo/players',
      '/servers/e2e-demo/automation',
      '/servers/e2e-demo/automation/test',
      '/servers/e2e-demo/settings',
    ]
    for (const routePath of directRoutes) {
      const resp = await page.goto(routePath, { waitUntil: 'networkidle' })
      expect(resp?.status(), `direct GET ${routePath} status`).toBe(200)
      await assertRenderedWithoutNext404(
        page,
        new RegExp(`${routePath.replace(/\//g, '\\/')}(?:\\?.*)?$`),
        `direct ${routePath}`,
      )
    }

    // EN: 3) Verify full page reload (F5) on formerly affected routes returns HTTP 200 without 404.
    // JA: 3) 404 発生対象だった主要ルートでのリロード（F5 相当）が HTTP 200 かつ正常描画されることを検証する。
    for (const reloadPath of ['/servers', '/admin/logs', '/servers/e2e-demo/logs']) {
      const goResp = await page.goto(reloadPath, { waitUntil: 'networkidle' })
      expect(goResp?.status(), `pre-reload GET ${reloadPath} status`).toBe(200)
      const reloadResp = await page.reload({ waitUntil: 'networkidle' })
      expect(reloadResp?.status(), `reload GET ${reloadPath} status`).toBe(200)
      await assertRenderedWithoutNext404(
        page,
        new RegExp(`${reloadPath.replace(/\//g, '\\/')}(?:\\?.*)?$`),
        `reload ${reloadPath}`,
      )
    }

    tracker.assertNoErrors()
  })
})

test.describe('SectorTail automation smoke flow', () => {
  test('redirects the former scheduler URLs temporarily and keeps the query', async ({ page }) => {
    const redirects = [
      ['/admin/scheduler', '/admin/automation'],
      ['/admin/scheduler/test', '/admin/automation/test'],
      ['/servers/e2e-demo/scheduler', '/servers/e2e-demo/automation'],
      ['/servers/e2e-demo/scheduler/test', '/servers/e2e-demo/automation/test'],
    ]
    for (const [source, destination] of redirects) {
      const response = await page.request.get(`${source}?type=event&profileId=a%26b`, { maxRedirects: 0 })
      expect(response.status(), `GET ${source}`).toBe(307)
      const location = new URL(response.headers().location, 'http://localhost')
      expect(location.pathname).toBe(destination)
      expect(location.searchParams.get('type')).toBe('event')
      expect(location.searchParams.get('profileId')).toBe('a&b')
    }
    // EN: These paths never existed, so they must stay unavailable instead of redirecting.
    // JA: 元から存在しないパスのため、転送せず 404 のままであることを確認する。
    for (const path of ['/scheduler', '/automation']) {
      expect((await page.request.get(path, { maxRedirects: 0 })).status(), `GET ${path}`).toBe(404)
    }
  })

  test('creates an event automation that runs once per event and fills history and notifications', async ({ page }) => {
    test.setTimeout(120_000)
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)

    // EN: Follow the redirect with the real service worker in control of the page.
    // JA: 実際の Service Worker がページを制御している状態で転送を確認する。
    await page.waitForFunction(() => navigator.serviceWorker?.controller != null, undefined, { timeout: 20_000 })
    await page.goto('/admin/scheduler?type=event', { waitUntil: 'networkidle' })
    await assertRenderedWithoutNext404(page, /\/admin\/automation\?type=event$/, 'redirect /admin/scheduler')

    const name = `E2E-webhook-${Date.now()}`
    await page.getByRole('button', { name: /^(Create|新規作成)$/ }).click()
    const editor = page.getByRole('dialog')
    await editor.getByRole('button', { name: /^(Event|イベント)/ }).click()
    await editor.getByRole('button', { name: /Start from Scratch|空白から作成/ }).click()
    await editor.getByLabel(/^(Name|名前)/).fill(name)
    await expect(editor.getByRole('radio', { name: /Failures only|失敗時のみ/ })).toBeChecked()
    await editor.getByRole('radio', { name: /^(Always|常に表示)/ }).check({ force: true })

    await editor.getByRole('tab', { name: /^(Trigger|トリガー)/ }).click()
    await editor.getByRole('combobox', { name: /Event|イベント/ }).first().selectOption('external.webhook')
    await editor.getByRole('tab', { name: /^(Actions|アクション)/ }).click()
    await editor.getByRole('button', { name: /Add action|アクションを追加/ }).click()
    await editor.locator('select:has(option[value="execution_control"])').selectOption('execution_control')
    await editor.locator('select:has(option[value="wait"])').selectOption('wait')

    for (const tab of [/^(Basic|基本)/, /^(Trigger|トリガー)/, /^(Conditions|条件)/, /^(Actions|アクション)/, /^(Options|詳細)/]) {
      await page.setViewportSize({ width: 390, height: 844 })
      await editor.getByRole('tab', { name: tab }).click()
      const width = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth])
      expect(width[0], `horizontal overflow on ${tab}`).toBeLessThanOrEqual(width[1])
    }
    for (const width of [390, 360]) {
      await page.setViewportSize({ width, height: 844 })
      const tabs = await editor.getByRole('tab').evaluateAll((nodes) =>
        nodes.map((node) => {
          const box = node.getBoundingClientRect()
          const label = node.querySelector('span') as HTMLElement
          return { top: Math.round(box.top), right: box.right, clipped: label.scrollWidth > label.clientWidth }
        }),
      )
      expect(new Set(tabs.map((item) => item.top)).size, `tabs share one row at ${width}px`).toBe(1)
      expect(tabs.every((item) => item.right <= width && !item.clipped), `tabs fully visible at ${width}px`).toBe(true)
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    await editor.getByRole('button', { name: /^(Save|保存)$/ }).click()
    await expect(editor).toHaveCount(0, { timeout: 15_000 })
    await expect(page.getByText(name)).toBeVisible()

    const created = (await (await page.request.get('/api/automations')).json()).find(
      (item: { name: string }) => item.name === name,
    )
    expect(created.trigger.type).toBe('event')
    expect(created.notification_center_mode).toBe('always')
    const statuses = async () =>
      (await (await page.request.get(`/api/automations/${created.id}/executions`)).json()).map(
        (item: { status: string }) => item.status,
      )
    const notified = async () =>
      (await (await page.request.get(`/api/notifications?keyword=${encodeURIComponent(name)}`)).json()).length
    const csrf = (await page.context().cookies()).find((cookie) => cookie.name === 'st_csrf_token')?.value || ''
    for (const expectedRuns of [1, 2]) {
      const pushed = await page.request.post('/api/automations/events', {
        headers: { 'X-CSRF-Token': csrf },
        data: { kind: 'webhook', value: `build-${expectedRuns}` },
      })
      expect(pushed.status()).toBe(200)
      await expect.poll(statuses, { timeout: 20_000 }).toEqual(Array(expectedRuns).fill('success'))
      // EN: Wait past two polling cycles to prove a consumed event does not start another run.
      // JA: 監視周期 2 回分を超えて待ち、処理済みのイベントが再び実行を始めないことを確かめる。
      await page.waitForTimeout(6_000)
      expect(await statuses()).toHaveLength(expectedRuns)
      expect(await notified()).toBe(expectedRuns)
    }

    await page.getByRole('tab', { name: /^(Schedule|スケジュール)/ }).click()
    await expect(page).toHaveURL(/type=schedule$/)
    await expect(page.getByText(name)).toHaveCount(0)
    await page.getByRole('tab', { name: /^(Event|イベント)/ }).click()
    await expect(page.getByText(name)).toBeVisible()
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })
})

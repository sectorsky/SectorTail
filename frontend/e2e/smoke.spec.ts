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
      '/admin/scheduler',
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
      '/servers/e2e-demo/scheduler',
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

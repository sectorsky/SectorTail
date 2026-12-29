// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Playwright browser smoke tests verifying auth routing, About modal OSS compliance,
 *     bootstrap password rotation gate, dashboard load, and responsive viewports.
 * JA: 認証リダイレクト、About モーダルと OSS ライセンス表示、初期パスワード変更強制、
 *     ダッシュボード遷移、およびレスポンシブ表示を検証する Playwright スモークテスト。
 */
import { randomBytes } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { expect, test } from '@playwright/test'
import {
  assertNoRawI18nKeys,
  assertRenderedWithoutNext404,
  mockE2eDemoServerApis,
  mockServerCreation,
  setupGuide,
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
    await expect(page.getByRole('button', { name: /Sign in with a passkey|パスキーでログイン/i })).toBeVisible({
      timeout: 15_000,
    })

    tracker.assertNoErrors()
  })

  test('renders AboutAppModal legal notices and OSS package tabs before login', async ({ page }) => {
    const tracker = trackBrowserErrors(page)

    await page.goto('/', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /About SectorTail|SectorTail について/i }).click()

    await expect(page.getByText('SectorSky', { exact: false }).first()).toBeVisible()
    await expect(page.getByText('GPL-3.0-or-later')).toBeVisible()
    await expect(page.getByText(/NOT AN OFFICIAL MINECRAFT|Mojang/i).first()).toBeVisible()

    await page.getByRole('tab', { name: /Used by the screens|画面で使うソフト/ }).click()
    await expect(page.getByText(/next@|react@|axios@/i).first()).toBeVisible({ timeout: 15_000 })

    await page.getByRole('tab', { name: /Used by the core|本体で使うソフト/ }).click()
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
    await expect(page.getByText(/Change your password first|最初にパスワードを変えてください/)).toHaveCount(0, { timeout: 15_000 })

    await page.goto('/dashboard', { waitUntil: 'networkidle' })
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })

    // EN: A new installation is greeted by the setup guide, which stays away once it has been closed.
    // JA: 新しく導入した環境では「はじめの案内」が開き、一度閉じたあとは表示されない。
    await expect(setupGuide(page)).toBeVisible({ timeout: 15_000 })
    await setupGuide(page).getByRole('button', { name: /^(Later|あとで)$/ }).click()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await page.reload({ waitUntil: 'networkidle' })
    await expect(page.getByRole('heading', { name: /No servers yet|サーバーはまだありません/ })).toBeVisible()
    await expect(page.getByRole('dialog')).toHaveCount(0)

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

    // EN: Verify /security renders the passkeys card and /admin/security renders the passkey and SSO provider settings.
    // JA: /security のパスキーのカードと、/admin/security のパスキー・SSO の設定が表示されることを検証する。
    await page.goto('/security', { waitUntil: 'networkidle' })
    await expect(page.getByRole('heading', { name: /^(Passkeys|パスキー)$/ })).toBeVisible({ timeout: 15_000 })
    await assertNoRawI18nKeys(page)

    await page.goto('/admin/security', { waitUntil: 'networkidle' })
    await expect(page.getByText(/Advanced passkey settings|パスキーのくわしい設定/).first()).toBeVisible({
      timeout: 15_000,
    })
    await expect(page.getByRole('heading', { name: /Sign in with other services \(SSO\)|外部サービスでのログイン（SSO）/ })).toBeVisible({
      timeout: 15_000,
    })
    await assertNoRawI18nKeys(page)

    // EN: Verify /admin/network renders the connection check, the tunnels, and the programs that run them.
    // JA: /admin/network に、回線の診断・トンネルの一覧・トンネルを動かすプログラムが表示されることを検証する。
    await page.goto('/admin/network', { waitUntil: 'networkidle' })
    await expect(page.getByRole('heading', { name: /Does port forwarding work here|この回線でポート開放を使えるか/ })).toBeVisible({
      timeout: 15_000,
    })
    await expect(page.getByText(/Programs that run the tunnels|トンネルを動かすプログラム/).first()).toBeVisible({ timeout: 15_000 })
    await expect(page.getByRole('heading', { name: /^(Tunnels|トンネル)$/ })).toBeVisible({
      timeout: 15_000,
    })
    await assertNoRawI18nKeys(page)

    // EN: Verify the outside services tab of /admin/settings disables the SFTP restart while SFTP is off.
    // JA: /admin/settings の外部サービスのタブで、SFTP が無効のときに再起動ボタンを押せないことを検証する。
    await page.goto('/admin/settings', { waitUntil: 'networkidle' })
    await page.getByRole('tab', { name: /Outside services|外部サービス/ }).click()
    const sftpRestartBtn = page.getByRole('button', { name: /Restart SFTP|SFTP を再起動/ })
    await expect(sftpRestartBtn).toBeDisabled({ timeout: 10_000 })
    await assertNoRawI18nKeys(page)

    // EN: Verify the search leads to a setting from .env, and that a change to it can be saved and undone.
    // JA: 検索から .env の設定へ移動でき、変更の保存と取り消しができることを検証する。
    await page.getByRole('combobox', { name: /Search settings|設定を検索/ }).fill('IMPORT_MAX_ENTRIES')
    await page.keyboard.press('Enter')
    const entryLimit = page.locator('[data-setting="IMPORT_MAX_ENTRIES"]')
    const saveSettings = page.getByRole('button', { name: /Save settings|設定を保存/ })
    await expect(entryLimit.locator('input')).toBeFocused({ timeout: 10_000 })
    await expect(entryLimit.locator('input')).toHaveValue('1000000')
    await entryLimit.locator('input').fill('5000')
    await saveSettings.click()
    await expect(saveSettings).toHaveCount(0)
    await expect(entryLimit).toContainText(/Changed|変更済み/)
    await page.reload({ waitUntil: 'networkidle' })
    await page.getByRole('combobox', { name: /Search settings|設定を検索/ }).fill('IMPORT_MAX_ENTRIES')
    await page.keyboard.press('Enter')
    await expect(entryLimit.locator('input')).toHaveValue('5000')
    await entryLimit.getByRole('button', { name: /Return to the initial value|初期値に戻す/ }).click()
    await saveSettings.click()
    await expect(saveSettings).toHaveCount(0)
    await expect(entryLimit.locator('input')).toHaveValue('1000000')
    await assertNoRawI18nKeys(page)

    // EN: Verify /admin/logs offers translated kinds of logs and says which part of SectorTail wrote each file.
    // JA: /admin/logs で、ログの種類が翻訳されて選べ、各ファイルを書いた部分が示されることを検証する。
    await page.goto('/admin/logs', { waitUntil: 'networkidle' })
    const logKinds = page.getByRole('main').getByRole('combobox').first()
    await expect(logKinds.locator('option', { hasText: /Screen service|画面を表示するしくみ/ })).toHaveCount(1)
    await expect(page.getByText(/Main \(backend\)|本体 \(backend\)/).first()).toBeVisible({ timeout: 15_000 })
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
    await page.getByRole('button', { name: /Find and add|探して追加/ }).first().click()
    const catalogue = page.getByRole('dialog')
    for (const providerName of ['Modrinth', 'CurseForge', 'Hangar', 'SpigotMC']) {
      await expect(catalogue.getByRole('tab', { name: providerName, exact: true })).toBeVisible({ timeout: 10_000 })
    }
    await catalogue.getByRole('button', { name: /^(Close|閉じる)$/ }).click()
    await expect(catalogue).toHaveCount(0, { timeout: 10_000 })

    await page.getByRole('tab', { name: /Datapacks|データパック/i }).click()
    await expect(page.getByText(/No datapacks yet|まだデータパックがありません/)).toBeVisible({
      timeout: 10_000,
    })
    await expect(page.getByRole('button', { name: /Upload \(\.zip\)|アップロード \(\.zip\)/i })).toBeVisible()
    await assertNoRawI18nKeys(page)

    tracker.assertNoErrors()
  })

  test('moves through the sidebar, settings hub, and server tabs without a Next.js 404', async ({ page }) => {
    test.setTimeout(120_000)
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await mockE2eDemoServerApis(page)
    await page.setViewportSize({ width: 1440, height: 900 })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
    await assertRenderedWithoutNext404(page, /\/dashboard$/, 'post-login /dashboard')

    // EN: Verify client-side navigation through the sidebar, the settings hub, and the tabs inside a server.
    // JA: サイドバー・設定の入口・サーバー内のタブによるクライアントサイド遷移を検証する。
    const clientNavTargets: Array<[scope: string, targetPath: string]> = [
      ['aside', '/analytics'],
      ['aside', '/notifications'],
      ['main', '/alerts/incidents'],
      ['main', '/alerts'],
      ['aside', '/settings'],
      ['main', '/admin/logs'],
      ['header', '/settings'],
      ['main', '/admin/update'],
      ['aside', '/servers'],
      ['[role="menu"]', '/files'],
      ['aside', '/servers/e2e-demo'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/console'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/players'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/backup'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/automation'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/files'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/settings'],
      ['nav[aria-label*="E2E Demo Paper"]', '/servers/e2e-demo/mods'],
      ['aside', '/dashboard'],
    ]
    for (const [scope, targetPath] of clientNavTargets) {
      if (scope === '[role="menu"]') {
        await page.getByRole('main').getByRole('button', { name: /More actions|そのほかの操作/ }).first().click()
      }
      const link = page.locator(`${scope} a[href="${targetPath}"]`).first()
      await expect(link, `link to ${targetPath} missing in ${scope}`).toBeVisible({ timeout: 10_000 })
      await link.click()
      await page.waitForLoadState('networkidle')
      await assertRenderedWithoutNext404(
        page,
        new RegExp(`${targetPath.replace(/\//g, '\\/')}(?:\\?.*)?$`),
        `client nav ${targetPath}`,
      )
    }

    tracker.assertNoErrors()
  })

  // EN: Every page opened by URL returns HTTP 200, renders its own content, and fits a narrow phone.
  // JA: すべての画面について、URL を直接開いて HTTP 200 と本文の表示を確認し、幅の狭いスマホに収まることを検証する。
  const directRouteGroups: Record<string, string[]> = {
    'account and administration pages': [
        '/dashboard',
        '/settings',
        '/alerts/incidents/e2e-incident',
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
    ],
    'server pages': [
        '/servers/e2e-demo',
        '/servers/e2e-demo/console',
        '/servers/e2e-demo/mods',
        '/servers/e2e-demo/edit',
        '/servers/e2e-demo/logs',
        '/servers/e2e-demo/files',
        '/servers/e2e-demo/backup',
        '/servers/e2e-demo/players',
        '/servers/e2e-demo/automation',
        '/servers/e2e-demo/automation/test',
        '/servers/e2e-demo/settings',
        '/server-groups/e2e-group',
        '/server-groups/e2e-group/automation',
        '/server-groups/e2e-group/automation/test',
    ],
  }
  for (const [group, routes] of Object.entries(directRouteGroups)) {
    test(`opens ${group} directly and on a narrow phone`, async ({ page }) => {
      test.setTimeout(150_000)
      test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
      const tracker = trackBrowserErrors(page)
      await mockE2eDemoServerApis(page)
      await page.setViewportSize({ width: 1440, height: 900 })
      await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
      for (const routePath of routes) {
        const resp = await page.goto(routePath, { waitUntil: 'networkidle' })
        expect(resp?.status(), `direct GET ${routePath} status`).toBe(200)
        await assertRenderedWithoutNext404(
          page,
          new RegExp(`${routePath.replace(/\//g, '\\/')}(?:\\?.*)?$`),
          `direct ${routePath}`,
        )
        // EN: No screen may scroll sideways on a narrow phone.
        // JA: 幅の狭いスマホで、どの画面も横にはみ出さないことを確認する。
        await page.setViewportSize({ width: 360, height: 740 })
        await expect
          .poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), {
            message: `horizontal overflow on ${routePath}`,
            timeout: 5_000,
          })
          .toBeLessThanOrEqual(0)
        await page.setViewportSize({ width: 1440, height: 900 })
      }

      tracker.assertNoErrors()
    })
  }

  test('reloads key pages and answers the sign-in return pages', async ({ page }) => {
    test.setTimeout(90_000)
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await mockE2eDemoServerApis(page)
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)

    // EN: These pages forward the visitor as soon as they load, so only their response is checked.
    // JA: 表示直後に別の画面へ移動するページのため、応答だけを確認する。
    for (const forwardingPath of ['/', '/~offline', '/auth/sso/callback', '/oauth/callback']) {
      expect((await page.request.get(forwardingPath)).status(), `GET ${forwardingPath}`).toBe(200)
    }

    // EN: Verify full page reload (F5) on formerly affected routes returns HTTP 200 without 404.
    // JA: 404 発生対象だった主要ルートでのリロード（F5 相当）が HTTP 200 かつ正常描画されることを検証する。
    for (const reloadPath of ['/servers', '/settings', '/admin/logs', '/servers/e2e-demo/logs']) {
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

test.describe('SectorTail first server smoke flow', () => {
  test('leads from the settings page to a server that is restarted and backed up automatically', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await page.setViewportSize({ width: 390, height: 844 })
    const sent = await mockServerCreation(page)
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)

    await page.goto('/settings', { waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Getting started guide|はじめの案内/ }).click()
    await setupGuide(page).getByRole('button', { name: /^(Next|次へ)$/ }).click()
    await page.getByRole('dialog').getByRole('button', { name: /Create a new one|新しく作る/ }).click()

    const dialog = page.getByRole('dialog')
    const next = dialog.getByRole('button', { name: /^(Next|次へ)$/ })
    await expect(dialog.getByRole('heading', { name: /How do you want to play|どう遊びますか/ })).toBeVisible()
    await expect(dialog.getByRole('radio', { checked: true })).toHaveCount(1)
    await next.click()
    await next.click()
    await expect(dialog.getByRole('alert')).toBeVisible()
    await dialog.getByRole('textbox', { name: /^(Server name|サーバーの名前)/ }).fill('First World')
    await next.click()

    // EN: Both kinds of care are already on; only the terms still need an answer.
    // JA: 自動の世話は 2 つともオンの状態で始まり、規約への同意だけが残っている。
    await expect(dialog.getByRole('switch', { checked: true })).toHaveCount(2)
    const create = dialog.getByRole('button', { name: /Create the server|サーバーを作る/ })
    await create.click()
    await expect(dialog.getByRole('alert')).toBeVisible()
    expect(sent.server).toBeNull()
    await dialog.getByRole('checkbox', { name: /EULA/ }).check()
    await create.click()

    await expect(dialog.getByRole('heading', { name: /First World/ })).toBeVisible()
    await expect(dialog.getByText(/you can play with friends|友達と遊べる/)).toBeVisible()
    expect(sent.server).toMatchObject({ name: 'First World', server_type: 'paper', mc_version: '1.21.4', eula_accepted: true, auto_restart_on_crash: true })
    expect(sent.backup).toMatchObject({ max_keep_count: 7 })
    expect(sent.automation).toMatchObject({
      trigger: { type: 'event', events: [{ kind: 'state.changed' }, { kind: 'state.changed' }] },
      conditions: { children: [{ kind: 'played_minutes', value: 10 }] },
      tasks: [{ task_type: 'backup_run_profile', params: { profile_id: 'e2e-profile' } }],
    })
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })

  test('puts a server into a group, shows it in the list and the sidebar, and takes the group apart', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await mockE2eDemoServerApis(page)
    let group: Record<string, unknown> | null = null
    const base = { id: 'e2e-demo', name: 'e2e-demo', display_name: 'E2E Demo Paper', server_type: 'paper', mc_version: '1.21.4', status: 'stopped', port: 25565, tags: [] }
    const json = (body: unknown) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })
    await page.context().route(/\/api\/servers\/?(?:\?|$)/, (route) =>
      route.fulfill(json([{ ...base, ...(group && { group_id: 'net', group_name: group.name, group_position: 0 }) }])))
    await page.context().route(/\/api\/server-groups(?:\/net(?:\/(?:start|cancel))?)?(?:\?automations=0)?$/, (route) => {
      const method = route.request().method()
      const action = route.request().url().match(/net\/(start|cancel)$/)?.[1]
      if (action) {
        const run = { id: 'run', action: 'start', cancelling: false, can_cancel: true }
        group = { ...group, run: action === 'start'
          ? { ...run, status: 'running', can_resume: false, servers: [{ id: 'e2e-demo', state: 'preparing', reason: '' }] }
          : { ...run, status: 'cancelled', can_resume: true, servers: [{ id: 'e2e-demo', state: 'not_run', reason: '' }] } }
      } else if (method === 'POST') group = { id: 'net', revision: 1, has_hidden_servers: false, can_edit: true, run: null, automations: { total: 0, enabled: 0, can_edit: true }, ...route.request().postDataJSON() }
      if (method === 'DELETE') {
        group = null
        return route.fulfill({ status: 204 })
      }
      return route.fulfill(json(method === 'GET' ? (group ? [group] : []) : group))
    })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
    await page.goto('/servers', { waitUntil: 'networkidle' })
    const main = page.getByRole('main')
    await main.getByRole('button', { name: /^(More actions|そのほかの操作)$/ }).first().click()
    await page.getByRole('menuitem', { name: /Group servers together|サーバーをグループにまとめる/ }).click()
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('textbox').first().fill('E2E Network')
    await dialog.getByRole('button', { name: /Add E2E Demo Paper to the group|E2E Demo Paper をグループに追加/ }).click()
    await dialog.getByRole('button', { name: /^(Save|保存)$/ }).click()
    await expect(dialog).toBeHidden()
    expect(group).toMatchObject({ name: 'E2E Network', server_ids: ['e2e-demo'], ready_timeout_seconds: 600 })
    await expect(main.getByRole('region', { name: 'E2E Network' }).getByRole('link', { name: /E2E Demo Paper/ })).toBeVisible()
    await expect(page.getByRole('complementary').getByRole('list', { name: 'E2E Network' })).toBeVisible()

    await main.getByRole('button', { name: /^(Start all|まとめて起動)$/ }).click()
    await main.getByRole('status').getByRole('button', { name: /^(Cancel|中止)$/ }).click()
    await expect(main.getByRole('status').getByRole('button', { name: /^(Start the rest|続きから起動)$/ })).toBeVisible()
    await main.getByRole('status').getByRole('button', { name: /^(Close|閉じる)$/ }).click()
    await expect(main.getByRole('button', { name: /^(Start all|まとめて起動)$/ })).toBeVisible()
    await main.getByRole('button', { name: /E2E Network/ }).click()
    await page.getByRole('menuitem', { name: /^(Ungroup|グループを解除)$/ }).click()
    await page.getByRole('dialog').getByRole('button', { name: /^(Ungroup|グループを解除)$/ }).click()
    await expect(main.getByRole('region', { name: 'E2E Network' })).toHaveCount(0)
    await expect(main.getByRole('link', { name: /E2E Demo Paper/ })).toBeVisible()
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })
})

test.describe('SectorTail phone navigation smoke flow', () => {
  test('uses the bottom tab bar, keeps server controls reachable, and remembers the advanced settings choice', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await mockE2eDemoServerApis(page)
    await page.setViewportSize({ width: 390, height: 844 })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)

    const tabBar = page.getByRole('navigation', { name: /Main menu|メインメニュー/ })
    await expect(tabBar.getByRole('link')).toHaveCount(5)
    await expect(page.locator('aside')).toBeHidden()
    await tabBar.locator('a[href="/servers"]').click()
    await expect(page).toHaveURL(/\/servers$/)

    await page.goto('/servers/e2e-demo/backup', { waitUntil: 'networkidle' })
    await expect(page.getByRole('heading', { level: 1, name: 'E2E Demo Paper' })).toBeVisible()

    // EN: On a phone every page of the server is in view at once, without a list to open or a row to scroll sideways.
    // JA: スマホでは、一覧を開いたり横にスクロールしたりしなくても、サーバーのすべての画面が最初から見える。
    const sections = page.getByRole('navigation', { name: /^(Menu for E2E Demo Paper|E2E Demo Paper のメニュー)$/ })
    await expect(sections.getByRole('link')).toHaveCount(8)
    for (const link of await sections.getByRole('link').all()) await expect(link).toBeInViewport({ ratio: 1 })
    await expect(sections.locator('[aria-current="page"]')).toHaveAttribute('href', '/servers/e2e-demo/backup')
    await sections.locator('a[href="/servers/e2e-demo/players"]').click()
    await expect(page).toHaveURL(/\/servers\/e2e-demo\/players$/)
    await expect(sections.locator('[aria-current="page"]')).toHaveAttribute('href', '/servers/e2e-demo/players')
    // EN: The tiles scroll under the top bar. A low window makes sure that the page can scroll.
    // JA: タイルは、スクロールすると上部バーの下に隠れる。確実にスクロールできるよう、画面を低くして確かめる。
    await page.setViewportSize({ width: 390, height: 360 })
    const overBar = await page.evaluate(() => {
      window.scrollTo(0, 60)
      const bar = document.querySelector('header')!
      const y = bar.getBoundingClientRect().bottom - 8
      const covered = [40, 120, 200, 280, 350].filter((x) => !bar.contains(document.elementFromPoint(x, y)))
      const result = { scrolled: window.scrollY, covered }
      window.scrollTo(0, 0)
      return result
    })
    expect(overBar.scrolled).toBeGreaterThan(20)
    expect(overBar.covered).toEqual([])
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByRole('button', { name: /Close menu|メニューを閉じる/ }).click()
    await expect(sections).toBeHidden()
    await page.reload({ waitUntil: 'networkidle' })
    await page.getByRole('button', { name: /Open menu|メニューを開く/ }).click()
    await expect(sections).toBeVisible()
    await expect(page.getByRole('main').getByRole('button', { name: /^(Start|起動)$/ })).toBeVisible()

    await tabBar.locator('a[href="/settings"]').click()
    await expect(page).toHaveURL(/\/settings$/)
    const advanced = page.getByRole('switch', { name: /Always open advanced settings|くわしい設定をいつも開く/ })
    await expect(advanced).not.toBeChecked()
    await Promise.all([page.waitForResponse((res) => res.url().endsWith('/api/users/me/ui-preferences') && res.ok()), advanced.check({ force: true })])
    await page.reload({ waitUntil: 'networkidle' })
    await expect(advanced).toBeChecked()

    // EN: The overview is arranged on the page itself; the result survives a reload, and "Basic" brings the start back.
    // JA: 「概要」は画面の上で並べ替える。結果は再読み込み後も残り、「基本」を選ぶと初期の配置に戻せる。
    await page.goto('/servers/e2e-demo', { waitUntil: 'networkidle' })
    const saved = () => page.waitForResponse((res) => res.url().endsWith('/api/users/me/ui-preferences') && res.ok())
    const menu = page.getByRole('button', { name: /^(More actions|そのほかの操作)$/ }).first()
    const arrange = async () => {
      await menu.click()
      await page.getByRole('menuitem', { name: /^(Arrange|配置を変える)$/ }).click()
    }
    const always = page.getByRole('region', { name: /^(Always shown|いつも表示)$/ })
    const save = page.getByRole('main').getByRole('button', { name: /^(Save|保存)$/ })
    await expect(page.getByRole('button', { name: /Show on top|上に出す/ })).toHaveCount(0)
    await arrange()
    await page.getByRole('button', { name: /^(Minimal|最小限)$/ }).click()
    await expect(always.getByRole('group')).toHaveCount(1)
    await page.getByRole('button', { name: /^(Show on top|上に出す): (Basic information|基本の情報)$/ }).click()
    await expect(always.getByRole('group')).toHaveCount(2)
    await Promise.all([saved(), save.click()])
    await page.reload({ waitUntil: 'networkidle' })
    await arrange()
    await expect(always.getByRole('group')).toHaveCount(2)
    await page.getByRole('button', { name: /^(Basic|基本)$/ }).click()
    await Promise.all([saved(), save.click()])
    await expect(always).toHaveCount(0)
    await page.goto('/settings', { waitUntil: 'networkidle' })

    await page.getByRole('searchbox').fill('java')
    await expect(page.locator('main a[href="/admin/java"]')).toBeVisible()
    await expect(page.locator('main a[href="/admin/users"]')).toHaveCount(0)
    tracker.assertNoErrors()
  })
})

test.describe('SectorTail automation smoke flow', () => {
  test('answers 404 for paths that are not part of the application', async ({ page }) => {
    for (const path of ['/scheduler', '/automation', '/admin/scheduler', '/servers/e2e-demo/scheduler']) {
      expect((await page.request.get(path, { maxRedirects: 0 })).status(), `GET ${path}`).toBe(404)
    }
  })

  test('creates an event automation that runs once per event and fills history and notifications', async ({ page }) => {
    test.setTimeout(120_000)
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)

    // EN: Open the page with the real service worker in control, as on every visit after the first.
    // JA: 2 回目以降の訪問と同じく、実際の Service Worker がページを制御している状態で開く。
    await page.waitForFunction(() => navigator.serviceWorker?.controller != null, undefined, { timeout: 20_000 })
    await page.goto('/admin/automation?type=event', { waitUntil: 'networkidle' })
    await assertRenderedWithoutNext404(page, /\/admin\/automation\?type=event$/, '/admin/automation')

    const name = `E2E-webhook-${Date.now()}`
    await page.getByRole('button', { name: /^(Add|追加)$/ }).click()
    const editor = page.getByRole('dialog')
    await editor.getByRole('button', { name: /^(When something happens|何かが起きたとき)/ }).click()
    await editor.getByRole('button', { name: /Start from Scratch|空白から作成/ }).click()
    await editor.getByLabel(/^(Name|名前)/).fill(name)
    await expect(editor.getByRole('radio', { name: /Only failures|失敗したときだけ/ })).toBeChecked()
    await editor.getByRole('radio', { name: /^(Every run|いつも出す)/ }).check({ force: true })

    await editor.getByRole('tab', { name: /^(When|いつ)/ }).click()
    await editor.getByRole('combobox', { name: /Event|できごと/ }).first().selectOption('external.webhook')
    await editor.getByRole('tab', { name: /^(Actions|アクション)/ }).click()
    await editor.getByRole('button', { name: /Add action|アクションを追加/ }).click()
    await editor.locator('select:has(option[value="execution_control"])').selectOption('execution_control')
    await editor.locator('select:has(option[value="wait"])').selectOption('wait')

    // EN: On phones all five parts of the editor stay in view, and each name has to fit the narrow screen.
    // JA: スマホでも編集画面の 5 つの区分をすべて見せる。どの名前も狭い画面に収まることを確かめる。
    const entries = editor.getByRole('tab')
    const parts = [/^(Name|名前)/, /^(When|いつ)/, /^(Only if|条件)/, /^(Actions|アクション)/, /^(Fine-tuning|くわしい設定)/]
    for (const width of [390, 360]) {
      await page.setViewportSize({ width, height: 844 })
      await expect(entries).toHaveCount(parts.length)
      for (const part of parts) {
        const clipped = await entries.evaluateAll((nodes) =>
          nodes.filter((node) => node.scrollWidth > node.clientWidth || node.getBoundingClientRect().right > window.innerWidth).length,
        )
        expect(clipped, `entries cut off at ${width}px`).toBe(0)
        await entries.filter({ hasText: part }).click()
        const [content, viewport] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth])
        expect(content, `horizontal overflow on ${part} at ${width}px`).toBeLessThanOrEqual(viewport)
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    await editor.getByRole('button', { name: /^(Save|保存)$/ }).click()
    await expect(editor).toHaveCount(0, { timeout: 15_000 })
    await expect(page.getByRole('heading', { name })).toBeVisible()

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

    await page.getByRole('tab', { name: /^(Time|時刻)/ }).click()
    await expect(page).toHaveURL(/type=schedule$/)
    await expect(page.getByRole('heading', { name })).toHaveCount(0)
    await page.getByRole('tab', { name: /^(Event|できごと)/ }).click()
    await expect(page.getByRole('heading', { name })).toBeVisible()
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })
})

test.describe.serial('SectorTail folder import and file upload smoke flow', () => {
  test('imports a folder from the browser and lists the new server', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await page.route(/\/api\/servers\/[a-z-]+-(?:versions|builds)(?:\?|$)/, (route) => route.fulfill({ json: { versions: ['1.21.4'], stable_versions: ['1.21.4'] } }))
    // EN: The native folder picker cannot be operated by a test, so it returns a folder from the browser's own storage.
    // JA: OS のフォルダ選択画面はテストから操作できないため、ブラウザ内のストレージにあるフォルダを返すようにする。
    await page.addInitScript(() => {
      Object.assign(window, {
        showDirectoryPicker: async () => {
          const folder = await (await navigator.storage.getDirectory()).getDirectoryHandle('e2e-import', { create: true })
          const write = async (parent: FileSystemDirectoryHandle, name: string, data: string | Uint8Array<ArrayBuffer>) => {
            const file = await (await parent.getFileHandle(name, { create: true })).createWritable()
            await file.write(data)
            await file.close()
          }
          await write(folder, 'server.properties', 'server-port=25565\n')
          const world = await folder.getDirectoryHandle('world', { create: true })
          await write(world, 'level.dat', new Uint8Array(3 * 1024 * 1024))
          for (let index = 0; index < 20; index += 1) await write(world, `r.${index}.mca`, `region ${index}`)
          return folder
        },
      })
    })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
    await page.goto('/servers?openImport=1', { waitUntil: 'domcontentloaded' })

    const dialog = page.getByRole('dialog')
    const back = dialog.getByRole('button', { name: /^(Choose again|選び直す)$/ })
    for (const way of [/A ZIP or other archive|ZIP などの圧縮ファイル/, /The machine running SectorTail|SectorTail が動いている端末の中/, /A folder on this device|この端末のフォルダ/]) {
      await dialog.getByRole('button', { name: way }).click()
      // EN: The focus frame reaches 5px beyond the button and must not be cut off by the scrolling area.
      // JA: フォーカス枠はボタンの外側 5px まで広がる。スクロール領域で切れてはならない。
      const room = await back.evaluate((button) => button.getBoundingClientRect().top - button.closest('.overflow-y-auto')!.getBoundingClientRect().top)
      expect(room).toBeGreaterThanOrEqual(5)
      if (!way.test('この端末のフォルダ')) await back.click()
    }
    await dialog.getByRole('button', { name: /Choose folder|フォルダを選択/ }).click()
    await expect(dialog.getByText(/Everything has been sent|すべて送り終わりました/)).toBeVisible({ timeout: 30_000 })
    await dialog.getByText(/EULA/).click()
    await dialog.getByRole('button', { name: /^(Import|取り込む)$/ }).click()
    await expect(dialog).toHaveCount(0, { timeout: 30_000 })
    await expect(page.getByRole('main').getByText('e2e-import').first()).toBeVisible({ timeout: 20_000 })

    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })

  test('sends files and a folder in the file manager, asks about equal names, and survives an outage', async ({ page }) => {
    test.skip(!INITIAL_PASSWORD, 'Requires E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await page.addInitScript(() => {
      Object.assign(window, {
        showDirectoryPicker: async () => {
          const folder = await (await navigator.storage.getDirectory()).getDirectoryHandle('e2e-mods', { create: true })
          for (const name of ['a.jar', 'b.jar']) {
            const file = await (await folder.getFileHandle(name, { create: true })).createWritable()
            await file.write(name)
            await file.close()
          }
          return folder
        },
      })
    })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
    const serverId = await page.evaluate(async () => {
      const servers: { id: string; name: string }[] = await (await fetch('/api/servers')).json()
      return servers.find((server) => server.name === 'e2e-import')!.id
    })
    await page.goto(`/servers/${serverId}/files`, { waitUntil: 'networkidle' })

    const text = (name: string, content: string) => ({ name, mimeType: 'text/plain', buffer: Buffer.from(content) })
    await page.locator('input[type="file"]').first().setInputFiles([text('one.txt', '1'), text('two.txt', '2'), text('three.txt', '3')])
    await expect(page.getByText(/Files sent: 3|3 個のファイルを送りました/)).toBeVisible({ timeout: 20_000 })
    for (const name of ['one.txt', 'two.txt', 'three.txt']) await expect(page.getByText(name, { exact: true })).toBeVisible()

    await page.getByRole('button', { name: /^(Upload a folder|フォルダを送る)$/ }).click()
    await expect(page.getByText('e2e-mods', { exact: true })).toBeVisible({ timeout: 20_000 })

    await page.locator('input[type="file"]').first().setInputFiles([text('one.txt', 'changed')])
    await page.getByRole('radio', { name: /Keep both|両方残す/ }).click()
    await page.getByRole('button', { name: /^(Send|送る)$/ }).click()
    await expect(page.getByText('one (2).txt', { exact: true })).toBeVisible({ timeout: 20_000 })
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()

    // EN: Reloading the page when the network returns would end every upload of the tab.
    // JA: ネットワークが戻ったときにページを再読み込みすると、このタブのアップロードがすべて失われる。
    await page.evaluate(() => { document.documentElement.dataset.samePage = 'yes' })
    await page.context().setOffline(true)
    await page.waitForTimeout(1000)
    await page.context().setOffline(false)
    await expect(page.getByText('one (2).txt', { exact: true })).toBeVisible({ timeout: 20_000 })
    await page.waitForTimeout(1500)
    expect(await page.evaluate(() => document.documentElement.dataset.samePage)).toBe('yes')
  })

  test('saves a backup only in another folder, keeps nothing locally, and restores it', async ({ page }) => {
    const { SERVERS_DIR = '', BACKUP_DIR = '', BACKUP_ALLOWED_LOCAL_ROOTS: otherDisk = '' } = process.env
    test.skip(!INITIAL_PASSWORD || !otherDisk, 'Requires the folders and E2E_INITIAL_PASSWORD provided by run-smoke orchestrator')
    const tracker = trackBrowserErrors(page)
    await page.setViewportSize({ width: 390, height: 844 })
    await signInAndSkipMfa(page, 'admin', ROTATED_PASSWORD)
    const serverId = await page.evaluate(async () => {
      const servers: { id: string; name: string }[] = await (await fetch('/api/servers')).json()
      return servers.find((server) => server.name === 'e2e-import')!.id
    })
    await page.goto(`/servers/${serverId}/backup`, { waitUntil: 'networkidle' })
    const main = page.getByRole('main')
    const dialog = page.getByRole('dialog')
    const files = (folder: string) => fs.readdirSync(folder, { recursive: true, withFileTypes: true }).filter((entry) => entry.isFile())
    const found = files(SERVERS_DIR).find((entry) => entry.name === 'level.dat')!
    const level = path.join(found.parentPath, found.name)
    const world = randomBytes(1024 * 1024)
    fs.writeFileSync(level, world)

    await main.getByRole('button', { name: /^(Add settings|設定を追加)$/ }).click()
    await dialog.getByRole('textbox').first().fill('Other disk')
    await dialog.getByRole('tab', { name: /^(Where to save|保存する場所)$/ }).click()
    await dialog.getByRole('radio', { name: /Elsewhere only|別の場所だけ/ }).click()
    const save = dialog.getByRole('button', { name: /^(Save|保存)$/ })
    await save.click()
    await expect(dialog.getByRole('alert')).toBeInViewport()
    await dialog.getByRole('button', { name: /^(Add a place|場所を追加)$/ }).click()
    await dialog.getByRole('combobox', { name: /^(Type|種類)$/ }).selectOption('local')
    await dialog.getByPlaceholder('/mnt/usb/backups').fill(path.join(otherDisk, 'minecraft'))
    await save.click()
    await expect(dialog).toHaveCount(0)

    await main.getByRole('button', { name: /^(Back up now|今すぐ保存)$/ }).click()
    const restore = main.getByRole('button', { name: /^(Restore|元に戻す)$/ })
    await expect(restore).toHaveCount(1, { timeout: 30_000 })
    expect(files(BACKUP_DIR)).toEqual([])
    expect(files(otherDisk).map((entry) => path.extname(entry.name))).toContain('.zip')

    fs.writeFileSync(level, 'broken')
    await restore.click()
    await dialog.getByRole('button', { name: /^(Restore|元に戻す)$/ }).click()
    await page.getByRole('dialog', { name: /Restore this backup|元に戻しますか/ }).getByRole('button', { name: /^(Restore|元に戻す)$/ }).click()
    await expect.poll(() => fs.readFileSync(level).equals(world), { timeout: 30_000 }).toBe(true)
    await assertNoRawI18nKeys(page)
    tracker.assertNoErrors()
  })
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Playwright browser smoke tests verifying auth routing, About modal OSS compliance,
 *     bootstrap password rotation gate, dashboard load, and responsive viewports.
 * JA: 認証リダイレクト、About モーダルと OSS ライセンス表示、初期パスワード変更強制、
 *     ダッシュボード遷移、およびレスポンシブ表示を検証する Playwright スモークテスト。
 */
import { expect, test, type Page } from '@playwright/test'

const INITIAL_PASSWORD = process.env.E2E_INITIAL_PASSWORD || ''
const ROTATED_PASSWORD = 'SectorTailE2E!2026'

/**
 * EN: Attach browser console, uncaught pageerror, and HTTP 5xx listeners to enforce zero runtime failures.
 * JA: コンソールエラー・未捕捉例外・HTTP 5xx 応答を監視し、テスト終了時にゼロ件であることを検証する。
 */
function trackBrowserErrors(page: Page): {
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

test.describe.serial('SectorTail critical browser smoke flow', () => {
  test('redirects unauthenticated /dashboard visit cleanly to / login', async ({ page }) => {
    const tracker = trackBrowserErrors(page)

    await page.goto('/dashboard', { waitUntil: 'domcontentloaded' })
    await expect(page).toHaveURL(/\/(\?next=.*)?$/, { timeout: 20_000 })
    await expect(page.locator('input[autocomplete="username"]')).toBeVisible({ timeout: 20_000 })
    await expect(page.locator('input[autocomplete="current-password"]')).toBeVisible()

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
    await skipMfaButton.click()

    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await page.waitForLoadState('networkidle')
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 15_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })

    await page.reload({ waitUntil: 'networkidle' })
    await expect(page).toHaveURL(/\/dashboard$/, { timeout: 20_000 })
    await expect(page.locator('main, [role="main"], h1').first()).toBeVisible({ timeout: 15_000 })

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

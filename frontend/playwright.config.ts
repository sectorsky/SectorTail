// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Playwright browser E2E configuration targeting SectorTail production Next.js server.
 * JA: SectorTail 本番用 Next.js サーバーを対象とした Playwright E2E テスト設定。
 */
import fs from 'node:fs'
import { chromium, defineConfig } from '@playwright/test'

/**
 * EN: Resolve a Chromium-compatible browser executable path across CI and local hosts.
 * JA: CI およびローカル環境で利用可能な Chromium 系ブラウザ実行ファイルパスを解決する。
 */
function resolveExecutablePath(): string | undefined {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
  }
  try {
    const bundled = chromium.executablePath()
    if (bundled && fs.existsSync(bundled)) {
      return undefined
    }
  } catch {
    // EN: Fall through to system browser discovery when bundled browser lookup fails.
    // JA: 同梱ブラウザパス解決失敗時はシステムブラウザ探索へフォールバックする。
  }
  if (process.platform === 'linux' && fs.existsSync('/usr/bin/google-chrome')) {
    return '/usr/bin/google-chrome'
  }
  return undefined
}

const executablePath = resolveExecutablePath()

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://127.0.0.1:13100',
    locale: 'en-US',
    trace: 'retain-on-failure',
    launchOptions: executablePath ? { executablePath } : undefined,
  },
})

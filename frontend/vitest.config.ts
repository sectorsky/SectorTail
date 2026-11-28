// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Vitest configuration targeting frontend unit tests with `@/` alias resolution and jsdom.
 * JA: `@/` エイリアス解決および jsdom 環境を備えたフロントエンド単体テスト用 Vitest 設定。
 */
import path from 'node:path'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  test: {
    environment: 'jsdom',
    include: ['src/__tests__/**/*.test.ts'],
    clearMocks: true,
  },
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit and component tests verifying system log category i18n completeness, source process badges, and /admin/logs rendering.
 * JA: システムログ画面のカテゴリ翻訳網羅性、出力元プロセスバッジ、および /admin/logs 描画を検証する単体テスト。
 */

import fs from 'node:fs'
import path from 'node:path'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { BUILTIN_FALLBACK_EN, BUILTIN_FALLBACK_JA } from '@/contexts/i18nFallbacks'
import { ADMIN_LOG_CATEGORIES } from '@/hooks/useAdminLogs'
import { resolveAdminLogSource } from '@/components/logs/AdminLogSourceBadge'

const { mockList, mockTail } = vi.hoisted(() => ({
  mockList: vi.fn(),
  mockTail: vi.fn(),
}))

function lookupEnKey(dict: Record<string, unknown>, key: string): string {
  const parts = key.split('.')
  let cur: unknown = dict
  for (const part of parts) {
    if (!cur || typeof cur !== 'object' || !(part in (cur as Record<string, unknown>))) {
      return key
    }
    cur = (cur as Record<string, unknown>)[part]
  }
  return typeof cur === 'string' ? cur : key
}

vi.mock('@/components/layout/AppLayout', () => ({
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}))

vi.mock('@/contexts/I18nContext', async () => {
  const nodeFs = await import('node:fs')
  const nodePath = await import('node:path')
  const dictPath = nodePath.resolve(__dirname, '..', '..', '..', 'data', 'lang', 'en_US.json')
  const fullEnDict = JSON.parse(nodeFs.readFileSync(dictPath, 'utf8')) as Record<string, unknown>
  const stableT = (key: string): string => lookupEnKey(fullEnDict, key)
  return {
    useI18n: () => ({ t: stableT }),
  }
})

vi.mock('@/contexts/SettingsContext', () => ({
  useAppSettings: () => ({ formatDateTZ: (iso: string) => iso }),
}))

vi.mock('@/lib/api', () => ({
  adminLogsApi: {
    list: mockList,
    tail: mockTail,
    archiveEntries: vi.fn(),
    archiveTail: vi.fn(),
    getSettings: vi.fn().mockResolvedValue({
      data: { log_level: 'INFO', log_retention_days: 30, log_max_bytes: 10485760 },
    }),
    updateSettings: vi.fn(),
    downloadUrl: vi.fn(() => '/api/admin/logs/download'),
    downloadFileBlob: vi.fn(),
    downloadArchiveEntryBlob: vi.fn(),
  },
}))

import AdminLogsPage from '@/app/admin/logs/page'

async function flushPromises(): Promise<void> {
  await Promise.resolve()
  await Promise.resolve()
}

describe('AdminLogsPage & log source attribution', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
    mockList.mockResolvedValue({
      data: {
        files: [
          {
            filename: 'app/api_2026-12-06.log',
            category: 'app',
            size_bytes: 2048,
            modified_at: '2026-12-06T00:00:00Z',
          },
          {
            filename: 'server/nextjs.log',
            category: 'server',
            size_bytes: 1024,
            modified_at: '2026-12-06T00:00:00Z',
          },
        ],
      },
    })
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('defines cat_* and cat_hint_* keys for all ADMIN_LOG_CATEGORIES across EN/JA dictionaries and fallbacks', () => {
    const repoRoot = path.resolve(__dirname, '..', '..', '..')
    const enJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'data', 'lang', 'en_US.json'), 'utf8'))
    const jaJson = JSON.parse(fs.readFileSync(path.join(repoRoot, 'data', 'lang', 'ja_JP.json'), 'utf8'))

    for (const cat of ADMIN_LOG_CATEGORIES) {
      expect(typeof enJson.admin_logs[`cat_${cat}`]).toBe('string')
      expect(typeof jaJson.admin_logs[`cat_${cat}`]).toBe('string')
      expect(typeof BUILTIN_FALLBACK_EN.admin_logs[`cat_${cat}`]).toBe('string')
      expect(typeof BUILTIN_FALLBACK_JA.admin_logs[`cat_${cat}`]).toBe('string')

      expect(typeof enJson.admin_logs[`cat_hint_${cat}`]).toBe('string')
      expect(typeof jaJson.admin_logs[`cat_hint_${cat}`]).toBe('string')
      expect(typeof BUILTIN_FALLBACK_EN.admin_logs[`cat_hint_${cat}`]).toBe('string')
      expect(typeof BUILTIN_FALLBACK_JA.admin_logs[`cat_hint_${cat}`]).toBe('string')
    }
  })

  it('maps active and archived log categories accurately to backend/frontend process labels', () => {
    expect(resolveAdminLogSource('app').kind).toBe('backend')
    expect(resolveAdminLogSource('tasks').kind).toBe('backend')
    expect(resolveAdminLogSource('audit').kind).toBe('backend')
    expect(resolveAdminLogSource('server').kind).toBe('frontend')
    expect(resolveAdminLogSource('client').kind).toBe('browser')
    expect(resolveAdminLogSource('instances').kind).toBe('minecraft')
    expect(resolveAdminLogSource('archive', 'archive/2026-12/server_2026-12-05.zip').kind).toBe('frontend')
    expect(resolveAdminLogSource('archive', 'archive/2026-12/app_2026-12-05.zip').kind).toBe('backend')
  })

  it('renders localized cat_server tab, process source badges, and updates guide when switching categories', async () => {
    await act(async () => {
      root.render(<AdminLogsPage />)
      await flushPromises()
    })

    const initialText = container.textContent ?? ''
    expect(initialText).not.toContain('admin_logs.')
    expect(initialText).toContain('Frontend Server (server)')
    expect(initialText).toContain('sectortail-backend')
    expect(initialText).toContain('sectortail-frontend')
    expect(initialText).toContain(BUILTIN_FALLBACK_EN.admin_logs.cat_hint_all)

    const serverBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('Frontend Server (server)'),
    )
    expect(serverBtn).toBeTruthy()

    await act(async () => {
      serverBtn?.click()
      await flushPromises()
    })

    expect(container.textContent).toContain(BUILTIN_FALLBACK_EN.admin_logs.cat_hint_server)
  })
})

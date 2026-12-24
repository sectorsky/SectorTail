// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying DatapacksTabView unsupported state, metadata listing, and live apply dispatch.
 * JA: DatapacksTabView の非対応表示、一覧描画、およびライブコマンド送信の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockT, mockList, mockToggle, mockApplyLive } = vi.hoisted(() => ({
  mockT: (k: string, params?: Record<string, string>) => (params?.level ? `${k}:${params.level}` : k),
  mockList: vi.fn(),
  mockToggle: vi.fn(),
  mockApplyLive: vi.fn(),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: mockT }),
}))

vi.mock('@/lib/api/datapacks', () => ({
  datapacksApi: {
    list: mockList,
    upload: vi.fn(),
    toggle: mockToggle,
    remove: vi.fn(),
    search: vi.fn(),
    details: vi.fn(),
    install: vi.fn(),
    applyLive: mockApplyLive,
  },
}))

vi.mock('react-hot-toast', () => ({
  default: {
    success: vi.fn(),
    error: vi.fn(),
  },
}))

import DatapacksTabView from '@/components/server/datapacks/DatapacksTabView'

async function flushAsync() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })
}

describe('DatapacksTabView', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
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

  it('shows non-applicable notice for unsupported Proxy or Bedrock servers', async () => {
    mockList.mockResolvedValueOnce({
      data: {
        supported: false,
        unsupported_reason: 'i18n:api.datapacks.unsupported_server_type',
        level_name: '',
        datapacks_dir: '',
        server_running: false,
        items: [],
      },
    })

    await act(async () => {
      root.render(
        <DatapacksTabView
          serverId="srv-proxy"
          canWrite={true}
          canDelete={true}
          canConsoleWrite={true}
        />,
      )
    })
    await flushAsync()

    expect(container.textContent).toContain('datapacks.unsupported_title')
    expect(container.textContent).toContain('api.datapacks.unsupported_server_type')
  })

  it('renders datapack metadata and dispatches live console command after toggling on running server', async () => {
    mockList
      .mockResolvedValueOnce({
        data: {
          supported: true,
          unsupported_reason: '',
          level_name: 'survival_world',
          datapacks_dir: 'survival_world/datapacks',
          server_running: true,
          items: [
            {
              name: 'vanilla_tweaks.zip',
              base_name: 'vanilla_tweaks.zip',
              kind: 'zip',
              enabled: true,
              size_bytes: 2048,
              modified_at: 1700000000,
              pack_format: 48,
              supported_formats: null,
              description: 'Helpful vanilla tweaks',
              relative_path: 'survival_world/datapacks/vanilla_tweaks.zip',
            },
          ],
        },
      })
      .mockResolvedValueOnce({
        data: {
          supported: true,
          unsupported_reason: '',
          level_name: 'survival_world',
          datapacks_dir: 'survival_world/datapacks',
          server_running: true,
          items: [],
        },
      })

    mockToggle.mockResolvedValueOnce({
      data: {
        message: 'i18n:api.datapacks.toggled',
        name: 'vanilla_tweaks.zip.disabled',
        base_name: 'vanilla_tweaks.zip',
        enabled: false,
        server_running: true,
      },
    })
    mockApplyLive.mockResolvedValueOnce({
      data: {
        message: 'i18n:api.datapacks.live_applied',
        command: 'datapack disable "file/vanilla_tweaks.zip"',
      },
    })

    await act(async () => {
      root.render(
        <DatapacksTabView
          serverId="srv-java"
          serverVersion="1.21.1"
          canWrite={true}
          canDelete={true}
          canConsoleWrite={true}
        />,
      )
    })
    await flushAsync()

    expect(container.textContent).toContain('datapacks.world_badge:survival_world')
    expect(container.textContent).toContain('pack_format: 48')
    expect(container.textContent).toContain('Helpful vanilla tweaks')

    // EN: The menu and the dialog render outside the component. JA: メニューとダイアログは部品の外側に描画される。
    await act(async () => {
      (container.querySelector('button[aria-label="mods.item_actions"]') as HTMLButtonElement).click()
    })
    const toggleBtn = Array.from(document.body.querySelectorAll<HTMLElement>('[role="menuitem"]')).find((item) =>
      item.textContent?.includes('api.mods.disable_btn'),
    ) as HTMLElement
    expect(toggleBtn).toBeTruthy()
    await act(async () => {
      toggleBtn.click()
    })
    await flushAsync()

    expect(mockToggle).toHaveBeenCalledWith('srv-java', 'vanilla_tweaks.zip', false)
    expect(document.body.textContent).toContain('datapacks.live_modal_title')
    expect(document.body.textContent).toContain('/datapack disable "file/vanilla_tweaks.zip"')

    const applyBtn = Array.from(document.body.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('datapacks.live_apply_now_btn'),
    ) as HTMLButtonElement
    expect(applyBtn).toBeTruthy()

    await act(async () => {
      applyBtn.click()
    })
    await flushAsync()

    expect(mockApplyLive).toHaveBeenCalledWith('srv-java', {
      action: 'disable',
      name: 'vanilla_tweaks.zip',
    })
  })
})

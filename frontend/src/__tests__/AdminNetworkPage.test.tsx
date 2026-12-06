// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying AdminNetworkPage diagnostics, binary status, masked tunnels, and start action.
 * JA: AdminNetworkPage の診断結果表示、バイナリ状態、マスク済みトンネル一覧、および起動操作の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
  mockT,
  mockGetDiagnostics,
  mockGetSettings,
  mockListBinaries,
  mockListTunnels,
  mockStartTunnel,
  mockServerList,
} = vi.hoisted(() => ({
  mockT: (k: string) => k,
  mockGetDiagnostics: vi.fn(),
  mockGetSettings: vi.fn(),
  mockListBinaries: vi.fn(),
  mockListTunnels: vi.fn(),
  mockStartTunnel: vi.fn(),
  mockServerList: vi.fn(),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: mockT }),
}))

vi.mock('@/components/layout/AppLayout', () => ({
  default: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}))

vi.mock('@/lib/api', () => ({
  serverApi: {
    list: mockServerList,
  },
}))

vi.mock('@/lib/api/network', () => ({
  networkApi: {
    getDiagnostics: mockGetDiagnostics,
    getSettings: mockGetSettings,
    updateSettings: vi.fn(),
    listBinaries: mockListBinaries,
    installBinary: vi.fn(),
    listTunnels: mockListTunnels,
    createTunnel: vi.fn(),
    updateTunnel: vi.fn(),
    deleteTunnel: vi.fn(),
    startTunnel: mockStartTunnel,
    stopTunnel: vi.fn(),
  },
}))

vi.mock('react-hot-toast', () => ({
  default: {
    success: vi.fn(),
    error: vi.fn(),
  },
}))

import AdminNetworkPage from '@/app/admin/network/page'

async function flushAsync() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })
}

describe('AdminNetworkPage', () => {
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

  it('renders diagnostics guidance, binary statuses, and starts a configured tunnel endpoint', async () => {
    mockGetDiagnostics.mockResolvedValue({
      data: {
        is_container: true,
        docker_bridge_suspected: true,
        is_termux: false,
        is_windows: false,
        local_lan_ip: '172.17.0.2',
        gateway_ip: '172.17.0.1',
        gateway_name: '',
        upnp_available: false,
        natpmp_available: false,
        external_ip: '100.64.0.9',
        cgnat_suspected: true,
        guidance_keys: ['network.diag.guidance_docker_bridge', 'network.diag.guidance_cgnat'],
      },
    })
    mockGetSettings.mockResolvedValue({
      data: { panel_upnp_enabled: false, lease_seconds: 3600 },
    })
    mockListBinaries.mockResolvedValue({
      data: [
        {
          provider: 'playit',
          installed: true,
          source: 'managed',
          path: '/app/data/tunnels/bin/playit',
          installable: true,
          platform_note: '',
          official_url: 'https://playit.gg/download',
        },
        {
          provider: 'cloudflared',
          installed: false,
          source: 'missing',
          path: '',
          installable: true,
          platform_note: '',
          official_url: 'https://developers.cloudflare.com/',
        },
      ],
    })
    mockServerList.mockResolvedValue({
      data: [{ id: 'srv-1', name: 'Survival', display_name: 'Survival SMP', port: 25565 }],
    })
    mockListTunnels.mockResolvedValue({
      data: [
        {
          id: 'tun-1',
          name: 'Survival Playit',
          provider: 'playit',
          target_type: 'server',
          server_id: 'srv-1',
          protocol: 'tcp',
          local_port: 25565,
          enabled: true,
          auto_start: true,
          has_secret: true,
          config_summary: {},
          public_address: 'smp.joinmc.link',
          status: 'stopped',
          last_error: '',
          created_at: '2026-12-06T00:00:00Z',
          updated_at: '2026-12-06T00:00:00Z',
        },
      ],
    })
    mockStartTunnel.mockResolvedValue({ data: { id: 'tun-1', status: 'running' } })

    await act(async () => {
      root.render(<AdminNetworkPage />)
    })
    await flushAsync()

    expect(container.textContent).toContain('network.diag.guidance_docker_bridge')
    expect(container.textContent).toContain('network.diag.guidance_cgnat')
    expect(container.textContent).toContain('Survival Playit')
    expect(container.textContent).toContain('smp.joinmc.link')
    expect(container.textContent).toContain('network.tunnels.secret_configured')

    const startBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('network.tunnels.start_btn'),
    ) as HTMLButtonElement
    expect(startBtn).toBeTruthy()

    await act(async () => {
      startBtn.click()
    })
    await flushAsync()

    expect(mockStartTunnel).toHaveBeenCalledWith('tun-1')
  })
})

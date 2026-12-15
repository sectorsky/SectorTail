// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying immediate server download cancel and retry actions on NotificationCardItem and ServerCard.
 * JA: NotificationCardItem と ServerCard におけるサーバーダウンロード即時キャンセルおよび再試行操作の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockCancelDownload, mockDownloadJar, mockToastSuccess, mockToastError } = vi.hoisted(() => ({
  mockCancelDownload: vi.fn(),
  mockDownloadJar: vi.fn(),
  mockToastSuccess: vi.fn(),
  mockToastError: vi.fn(),
}))

vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement> & Record<string, unknown>) => {
      const domProps = { ...props }
      delete domProps.layout
      delete domProps.initial
      delete domProps.animate
      delete domProps.whileHover
      return <div {...domProps}>{children}</div>
    },
  },
}))

vi.mock('next/link', () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (k: string) => k }),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    hasPermission: () => true,
    hasServerPermission: () => true,
  }),
}))

vi.mock('@/components/server/ServerIcon', () => ({
  default: () => <span data-testid="server-icon" />,
}))

vi.mock('@/components/ConfirmActionModal', () => ({
  default: ({ open }: { open: boolean }) => (open ? <div data-testid="confirm-modal" /> : null),
}))

vi.mock('react-hot-toast', () => ({
  default: {
    success: mockToastSuccess,
    error: mockToastError,
  },
}))

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    serverApi: {
      ...actual.serverApi,
      cancelDownload: mockCancelDownload,
      downloadJar: mockDownloadJar,
    },
  }
})

import NotificationCardItem from '@/components/notifications/NotificationCardItem'
import ServerCard from '@/components/server/ServerCard'
import type { MinecraftServer } from '@/types'

function createSampleServer(overrides: Partial<MinecraftServer> = {}): MinecraftServer {
  return {
    id: 'srv-1',
    name: 'bedrock-test',
    display_name: 'Bedrock Test',
    server_type: 'bedrock',
    mc_version: '1.26.70.3',
    port: 19132,
    max_memory: '2G',
    min_memory: '1G',
    jvm_args: '',
    jar_file: 'bedrock_server',
    launch_file: 'bedrock_server',
    status: 'stopped',
    auto_restart: false,
    eula_accepted: true,
    jar_ready: false,
    motd: 'Bedrock Test Server',
    discord_channel_id: '',
    dynmap_url: '',
    created_at: '2026-12-14T00:00:00Z',
    ...overrides,
  }
}

describe('Server download cancel and retry UI', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
    mockCancelDownload.mockResolvedValue({ data: { message: 'i18n:api.servers.download_cancelled' } })
    mockDownloadJar.mockResolvedValue({ data: { message: 'i18n:api.servers.download_started' } })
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

  it('renders Cancel button on running server notification and triggers onCancel immediately', async () => {
    const onCancel = vi.fn()
    await act(async () => {
      root.render(
        <NotificationCardItem
          notif={{
            id: 'notif-srv-run',
            type: 'server',
            status: 'running',
            title: 'Server setup',
            message: 'Downloading',
            detail: '{"sub_progress":20,"sub_label_key":"tasks.phase_downloading"}',
            group_id: 'g1',
            progress: 20,
            created_at: '2026-12-14T00:00:00Z',
            server_id: 'srv-1',
          }}
          detailExpanded={false}
          isCancelling={false}
          isDecidingConfirmation={false}
          isDecidingProposal={false}
          isRetrying={false}
          t={(k) => k}
          onToggleDetail={vi.fn()}
          onCancel={onCancel}
          onConfirmationDecision={vi.fn()}
          onProposalDecision={vi.fn()}
          onRetry={vi.fn()}
          onNavigate={vi.fn()}
          onClose={vi.fn()}
        />,
      )
    })

    const cancelBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('notifications.cancel'),
    )
    expect(cancelBtn).toBeTruthy()
    await act(async () => {
      cancelBtn?.click()
    })
    expect(onCancel).toHaveBeenCalledTimes(1)
  })

  it('renders Retry button on expanded cancelled server notification with retry_endpoint', async () => {
    const onRetry = vi.fn()
    await act(async () => {
      root.render(
        <NotificationCardItem
          notif={{
            id: 'notif-srv-cancel',
            type: 'server',
            status: 'cancelled',
            title: 'Server setup',
            message: 'Cancelled',
            detail: '{"retry_endpoint":"/servers/srv-1/download-jar"}',
            group_id: 'g1',
            progress: 0,
            created_at: '2026-12-14T00:00:00Z',
            server_id: 'srv-1',
          }}
          detailExpanded={true}
          isCancelling={false}
          isDecidingConfirmation={false}
          isDecidingProposal={false}
          isRetrying={false}
          t={(k) => k}
          onToggleDetail={vi.fn()}
          onCancel={vi.fn()}
          onConfirmationDecision={vi.fn()}
          onProposalDecision={vi.fn()}
          onRetry={onRetry}
          onNavigate={vi.fn()}
          onClose={vi.fn()}
        />,
      )
    })

    const retryBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('common.retry'),
    )
    expect(retryBtn).toBeTruthy()
    await act(async () => {
      retryBtn?.click()
    })
    expect(onRetry).toHaveBeenCalledWith({ retry_endpoint: '/servers/srv-1/download-jar' })
  })

  it('renders inline Cancel button on ServerCard during download task without confirmation modal', async () => {
    const onRefresh = vi.fn()
    await act(async () => {
      root.render(
        <ServerCard
          server={createSampleServer()}
          tasks={[
            {
              id: 'task-dl-1',
              label: 'Bedrock',
              type: 'download',
              progress: 15,
              status: 'running',
              server_id: 'srv-1',
              created_at: '2026-12-14T00:00:00Z',
            },
          ]}
          onRefresh={onRefresh}
        />,
      )
    })

    const cancelBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('servers.cancel_download'),
    )
    expect(cancelBtn).toBeTruthy()
    expect(container.querySelector('[data-testid="confirm-modal"]')).toBeNull()

    await act(async () => {
      cancelBtn?.click()
      await Promise.resolve()
    })
    expect(mockCancelDownload).toHaveBeenCalledWith('srv-1')
    expect(container.querySelector('[data-testid="confirm-modal"]')).toBeNull()
    expect(mockToastSuccess).toHaveBeenCalledWith('servers.download_cancelled_toast')
    expect(onRefresh).toHaveBeenCalledTimes(1)
  })

  it('renders inline Retry Download button on incomplete stopped ServerCard', async () => {
    const onRefresh = vi.fn()
    await act(async () => {
      root.render(
        <ServerCard
          server={createSampleServer({ jar_ready: false, status: 'stopped' })}
          tasks={[]}
          onRefresh={onRefresh}
        />,
      )
    })

    const retryDlBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('servers.retry_download'),
    )
    expect(retryDlBtn).toBeTruthy()
    await act(async () => {
      retryDlBtn?.click()
      await Promise.resolve()
    })
    expect(mockDownloadJar).toHaveBeenCalledWith('srv-1')
    expect(mockToastSuccess).toHaveBeenCalledWith('servers.retry_download_started')
    expect(onRefresh).toHaveBeenCalledTimes(1)
  })
})

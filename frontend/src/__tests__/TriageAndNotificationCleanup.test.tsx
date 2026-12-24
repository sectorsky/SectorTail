// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying TriageWidget notification acknowledgement and NotificationCardItem delete/retry UI.
 * JA: TriageWidget の失敗通知確認操作と NotificationCardItem の削除・即座再試行ボタン挙動を検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement> & Record<string, unknown>) => {
      const domProps = { ...props }
      delete domProps.layout
      delete domProps.initial
      delete domProps.animate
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

import TriageWidget from '@/components/dashboard/widgets/TriageWidget'
import NotificationCardItem from '@/components/notifications/NotificationCardItem'

/** EN: The menu is drawn outside the card. JA: メニューはカードの外側に描画される。 */
async function openCardMenu(container: HTMLElement): Promise<HTMLElement[]> {
  await act(async () => (container.querySelector('button[aria-haspopup="menu"]') as HTMLButtonElement).click())
  return Array.from(document.body.querySelectorAll<HTMLElement>('[role="menuitem"]'))
}

describe('TriageWidget acknowledge and NotificationCardItem cleanup controls', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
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

  it('triggers onAcknowledgeNotification when Acknowledge button is clicked in TriageWidget', async () => {
    const onAck = vi.fn()
    await act(async () => {
      root.render(
        <TriageWidget
          data={{
            issue_count: 1,
            open_alerts: [],
            pending_confirmations: [],
            problem_servers: [],
            failed_notifications: [
              {
                id: 'notif-fail-triage',
                title: 'i18n:servers.server_setup_notif_title?server=Bedrock',
                message: 'i18n:notifications.interrupted_by_restart',
                server_id: 'srv-b1',
                created_at: '2026-12-15T00:00:00Z',
              },
            ],
            system_update: null,
          }}
          busyConfirmIds={{}}
          busyNotifIds={{}}
          onDecideConfirmation={vi.fn()}
          onAcknowledgeNotification={onAck}
        />,
      )
    })

    const ackBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('dashboard.triage_acknowledge'),
    )
    expect(ackBtn).toBeTruthy()
    await act(async () => {
      ackBtn?.click()
    })
    expect(onAck).toHaveBeenCalledWith('notif-fail-triage')
  })

  it('shows Retry on a failed notification and offers Delete in its menu', async () => {
    const onDelete = vi.fn()
    const onRetry = vi.fn()
    await act(async () => {
      root.render(
        <NotificationCardItem
          notif={{
            id: 'notif-fail-card',
            type: 'server',
            status: 'failed',
            title: 'Server setup',
            message: 'Interrupted',
            detail: '{"retry_endpoint":"/servers/srv-1/download-jar"}',
            group_id: 'g1',
            progress: 0,
            created_at: '2026-12-15T00:00:00Z',
            server_id: 'srv-1',
          }}
          detailExpanded={false}
          isCancelling={false}
          isDecidingConfirmation={false}
          isDecidingProposal={false}
          isRetrying={false}
          canDelete={true}
          isDeleting={false}
          t={(k) => k}
          onToggleDetail={vi.fn()}
          onCancel={vi.fn()}
          onConfirmationDecision={vi.fn()}
          onProposalDecision={vi.fn()}
          onRetry={onRetry}
          onDelete={onDelete}
          onNavigate={vi.fn()}
          onClose={vi.fn()}
        />,
      )
    })

    const retryBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('common.retry'),
    )
    expect(retryBtn).toBeTruthy()
    await act(async () => retryBtn?.click())
    const deleteItem = (await openCardMenu(container)).find((item) => item.textContent?.includes('common.delete'))
    expect(deleteItem).toBeTruthy()
    await act(async () => deleteItem?.click())
    expect(onRetry).toHaveBeenCalledWith({ retry_endpoint: '/servers/srv-1/download-jar' })
    expect(onDelete).toHaveBeenCalledTimes(1)
  })

  it('does not offer Delete on running notifications', async () => {
    await act(async () => {
      root.render(
        <NotificationCardItem
          notif={{
            id: 'notif-running-card',
            type: 'server',
            status: 'running',
            title: 'Downloading',
            message: 'In progress',
            detail: '{"phase":"download"}',
            group_id: 'g2',
            progress: 25,
            created_at: '2026-12-15T00:00:00Z',
            server_id: 'srv-1',
          }}
          detailExpanded={true}
          isCancelling={false}
          isDecidingConfirmation={false}
          isDecidingProposal={false}
          isRetrying={false}
          canDelete={false}
          t={(k) => k}
          onToggleDetail={vi.fn()}
          onCancel={vi.fn()}
          onConfirmationDecision={vi.fn()}
          onProposalDecision={vi.fn()}
          onRetry={vi.fn()}
          onDelete={vi.fn()}
          onNavigate={vi.fn()}
          onClose={vi.fn()}
        />,
      )
    })

    expect((await openCardMenu(container)).some((item) => item.textContent?.includes('common.delete'))).toBe(false)
  })
})

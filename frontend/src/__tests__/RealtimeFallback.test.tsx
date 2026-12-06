// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying RealtimeProvider WebSocket subscription, polling suppression, and automatic fallback.
 * JA: RealtimeProvider 接続時のイベント即時反応・高頻度ポーリング抑制および切断時自動フォールバックを検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockUser, mockIssueWsTicket, mockApiGet } = vi.hoisted(() => ({
  mockUser: { id: 'u1', username: 'admin', must_change_password: false },
  mockIssueWsTicket: vi.fn(),
  mockApiGet: vi.fn(),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: mockUser,
    isLoading: false,
  }),
}))

vi.mock('@/lib/api/events', () => ({
  eventsApi: {
    issueWsTicket: mockIssueWsTicket,
  },
  buildEventsWsUrl: (ticket: string) => `ws://localhost:11443/api/events/ws?ticket=${ticket}`,
}))

vi.mock('@/lib/api', () => ({
  default: { get: mockApiGet },
  getWsBase: () => 'ws://localhost:11443',
  isBackgroundNetworkError: () => false,
  isDocumentHidden: () => false,
  notificationApi: {
    list: vi.fn().mockResolvedValue({ data: [] }),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
  },
  resolveBuiltinMessage: (k: string) => k,
}))

import { RealtimeProvider, useRealtime } from '@/contexts/RealtimeContext'
import { useTaskPoller } from '@/hooks/useTaskPoller'

class FakeWebSocket {
  static CONNECTING = 0
  static OPEN = 1
  static CLOSING = 2
  static CLOSED = 3
  static instances: FakeWebSocket[] = []

  url: string
  readyState = FakeWebSocket.CONNECTING
  onopen: ((ev: Event) => void) | null = null
  onmessage: ((ev: MessageEvent) => void) | null = null
  onerror: ((ev: Event) => void) | null = null
  onclose: ((ev: CloseEvent) => void) | null = null
  sent: string[] = []

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(data: string) {
    this.sent.push(data)
  }

  close(code = 1000) {
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.({ code } as CloseEvent)
  }

  emitOpen() {
    this.readyState = FakeWebSocket.OPEN
    this.onopen?.(new Event('open'))
  }

  emitMessage(obj: Record<string, unknown>) {
    this.onmessage?.({ data: JSON.stringify(obj) } as MessageEvent)
  }
}

function ProbeComponent() {
  const { connected, status } = useRealtime()
  const { runningCount } = useTaskPoller()
  return (
    <div data-testid="probe">
      <span>{`${status}:${connected}:${runningCount}`}</span>
    </div>
  )
}

async function flushMicrotasks() {
  await act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })
}

describe('RealtimeProvider & transparent HTTP polling fallback', () => {
  let container: HTMLDivElement
  let root: Root
  const OriginalWs = globalThis.WebSocket

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.useFakeTimers()
    vi.clearAllMocks()
    FakeWebSocket.instances = []
    ;(globalThis as { WebSocket: unknown }).WebSocket = FakeWebSocket as unknown as typeof WebSocket
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
    vi.useRealTimers()
    ;(globalThis as { WebSocket: unknown }).WebSocket = OriginalWs
  })

  it('suppresses rapid polling when WS connects, handles push events, and falls back seamlessly on disconnect', async () => {
    mockIssueWsTicket.mockResolvedValue({ data: { ticket: 'rt-ticket-1', expires_in: 30, expires_at: '' } })
    mockApiGet.mockResolvedValue({ data: { tasks: [] } })

    await act(async () => {
      root.render(
        <RealtimeProvider>
          <ProbeComponent />
        </RealtimeProvider>,
      )
    })
    await flushMicrotasks()

    expect(FakeWebSocket.instances.length).toBe(1)
    const ws = FakeWebSocket.instances[0]

    await act(async () => {
      ws.emitOpen()
    })
    await flushMicrotasks()

    expect(container.textContent).toBe('connected:true:0')
    const callsAtConnect = mockApiGet.mock.calls.length

    // EN: Advancing 6s while WS is active must not fire 2s HTTP task polling.
    // JA: WebSocket 接続中に 6 秒経過しても 2 秒間隔の HTTP ポーリングが走らないことを確認する。
    await act(async () => {
      vi.advanceTimersByTime(6000)
    })
    await flushMicrotasks()
    expect(mockApiGet.mock.calls.length).toBe(callsAtConnect)

    // EN: Pushing a task.progress WS event triggers one debounced task refresh immediately.
    // JA: WS 経由の task.progress プッシュ受信で即座にデバウンス再取得が走ることを確認する。
    await act(async () => {
      ws.emitMessage({
        type: 'event',
        channel: 'notifications',
        event: 'task.progress',
        server_id: 'srv-1',
        timestamp: '2026-12-06T00:00:00Z',
        payload: { id: 't1', progress: 80 },
      })
      vi.advanceTimersByTime(300)
    })
    await flushMicrotasks()
    expect(mockApiGet.mock.calls.length).toBe(callsAtConnect + 1)

    // EN: Dropping WS reverts seamlessly to 2s HTTP polling without errors.
    // JA: WebSocket 切断時にエラー通知なしで即座に 2 秒間隔 HTTP ポーリングへ戻ることを確認する。
    await act(async () => {
      ws.close(1006)
    })
    await flushMicrotasks()
    expect(container.textContent).toBe('polling:false:0')

    const callsAfterDrop = mockApiGet.mock.calls.length
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2500)
      await vi.advanceTimersByTimeAsync(2500)
    })
    await flushMicrotasks()
    expect(mockApiGet.mock.calls.length).toBeGreaterThanOrEqual(callsAfterDrop + 2)
  })
})

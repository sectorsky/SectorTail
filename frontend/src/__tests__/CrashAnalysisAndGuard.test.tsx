// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests for the server crash card, the crash analysis panel of the log viewer, and crash notifications.
 * JA: サーバーのクラッシュカード、ログ画面の解析パネル、およびクラッシュ通知の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ getCrashes: vi.fn(), resetCrashGuard: vi.fn(), analyzeLog: vi.fn() }))
const i18n = vi.hoisted(() => ({ t: (key: string) => key }))

vi.mock('@/lib/api', () => ({ serverApi: api }))
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => i18n }))
vi.mock('react-hot-toast', () => ({ default: { success: vi.fn(), error: vi.fn() } }))
vi.mock('next/link', () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>{children}</a>
  ),
}))

import LogCrashAnalysisPanel from '@/components/logs/LogCrashAnalysisPanel'
import NotificationCrashSummary from '@/components/notifications/NotificationCrashSummary'
import type { NotificationItem } from '@/components/notifications/notificationHelpers'
import ServerCrashCard from '@/components/server/detail/ServerCrashCard'
import type { CrashAnalysis, CrashGuardState, MinecraftServer, ServerCrashOverview } from '@/types'

const analysis: CrashAnalysis = {
  category: 'mod_error',
  params: { exception: 'java.lang.NullPointerException' },
  suspects: [
    { id: 'beta', name: 'Beta', version: '2.0', file: 'beta.jar', confidence: 'high', evidence: 'at com.beta.Core' },
  ],
  evidence: ['Caused by: java.lang.NullPointerException'],
  source_log_id: 'crash-reports/crash-1-server.txt',
}

function overview(state: CrashGuardState, occurredAt = new Date().toISOString()): ServerCrashOverview {
  return {
    guard: {
      state,
      reason: state === 'closed' ? '' : 'window_limit',
      tripped_at: null,
      window_minutes: 30,
      max_restarts: 3,
    },
    items: [{ ...analysis, id: 'c1', occurred_at: occurredAt, exit_code: 1, uptime_seconds: 60, guard_reason: '' }],
  }
}

describe('Crash analysis and guard UI', () => {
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
    await act(async () => root.unmount())
    container.remove()
  })

  const renderCard = async (status: string, props: Partial<React.ComponentProps<typeof ServerCrashCard>> = {}) => {
    await act(async () => {
      root.render(
        <ServerCrashCard
          server={{ id: 'srv-1', status, server_type: 'paper', jar_ready: true, eula_accepted: true } as MinecraftServer}
          canRead
          canStart
          canReadFiles
          busy={false}
          timezone="UTC"
          locale="en-US"
          onStart={vi.fn()}
          onGuardReset={vi.fn()}
          {...props}
        />,
      )
    })
  }
  const button = (label: string) =>
    [...container.querySelectorAll('button')].find((el) => el.textContent?.includes(label))

  it('explains the block, links to the analyzed log, and unblocks on request', async () => {
    api.getCrashes.mockResolvedValue({ data: overview('open') })
    api.resetCrashGuard.mockResolvedValue({ data: {} })
    const onStart = vi.fn()
    const onGuardReset = vi.fn()
    await renderCard('crashed', { onStart, onGuardReset })

    expect(container.textContent).toContain('crash.guard.open_title')
    expect(container.textContent).toContain('crash.guard.reason.window_limit')
    expect(container.textContent).toContain('Beta 2.0')
    const hrefs = [...container.querySelectorAll('a')].map((el) => el.getAttribute('href'))
    expect(hrefs).toEqual(['/servers/srv-1/logs?log=crash-reports%2Fcrash-1-server.txt', '/servers/srv-1/mods'])

    await act(async () => button('crash.start_server')?.click())
    expect(onStart).toHaveBeenCalledOnce()
    await act(async () => button('crash.reset')?.click())
    expect(api.resetCrashGuard).toHaveBeenCalledWith('srv-1')
    expect(onGuardReset).toHaveBeenCalledOnce()
  })

  it('keeps the start button disabled until the server can be launched', async () => {
    api.getCrashes.mockResolvedValue({ data: overview('open') })
    await renderCard('crashed', {
      server: { id: 'srv-1', status: 'crashed', server_type: 'paper', jar_ready: false, eula_accepted: true } as MinecraftServer,
    })
    expect(button('crash.start_server')?.disabled).toBe(true)
  })

  it('hides actions without permission', async () => {
    api.getCrashes.mockResolvedValue({ data: overview('open') })
    await renderCard('crashed', { canStart: false, canReadFiles: false })
    expect(container.querySelectorAll('button')).toHaveLength(0)
    expect(container.querySelectorAll('a')).toHaveLength(1)
  })

  it('does not request or show crashes without console permission', async () => {
    await renderCard('crashed', { canRead: false })
    expect(api.getCrashes).not.toHaveBeenCalled()
    expect(container.textContent).toBe('')
  })

  it('disappears once the server runs normally and the crash is old', async () => {
    api.getCrashes.mockResolvedValue({ data: overview('closed', '2020-01-01T00:00:00Z') })
    await renderCard('running')
    expect(container.textContent).toBe('')
  })

  it('analyzes only crash logs in the log viewer', async () => {
    api.analyzeLog.mockResolvedValue({ data: analysis })
    await act(async () => root.render(<LogCrashAnalysisPanel serverId="srv-1" logId="logs/latest.log" />))
    expect(api.analyzeLog).not.toHaveBeenCalled()
    await act(async () => root.render(<LogCrashAnalysisPanel serverId="srv-1" logId={analysis.source_log_id} />))
    expect(container.textContent).toContain('crash.category.mod_error')
  })

  it('summarizes the cause in crash notifications and tolerates entries without analysis', async () => {
    const notif = { type: 'server_crash', server_id: 'srv-1' } as NotificationItem
    const render = (rest: Record<string, unknown>) =>
      act(async () => root.render(<NotificationCrashSummary notif={notif} rest={rest} t={i18n.t} onClose={vi.fn()} />))
    await render({ category: 'watchdog', suspects: ['Beta'] })
    expect(container.textContent).toContain('crash.category.watchdog')
    expect(container.textContent).toContain('Beta')
    await render({ reason: 'crash_limit_reached' })
    expect(container.textContent).not.toContain('crash.category')
  })
})

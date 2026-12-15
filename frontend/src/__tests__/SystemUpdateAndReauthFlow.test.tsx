// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Integration-style unit tests verifying step-up ReauthModal Portal stacking, cancellation UX,
 *     deferred restart flags, fast-restart idle recovery, and UpdateRestartOverlay stage progression.
 * JA: 再認証モーダルの Portal 前面描画・キャンセル挙動・再起動フラグ遅延・高速再起動時の idle 復帰・
 *     進捗オーバーレイのステップ判定を検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const {
  mockT,
  mockToastError,
  mockSecurityReauth,
  mockApplyTransport,
  mockGetStatus,
  mockCheckHealth,
  mockSetRestarting,
  mockPauseNotif,
  mockResumeNotif,
  mockOnRefreshCheck,
} = vi.hoisted(() => ({
  mockT: (k: string) => k,
  mockToastError: vi.fn(),
  mockSecurityReauth: vi.fn(),
  mockApplyTransport: vi.fn(),
  mockGetStatus: vi.fn(),
  mockCheckHealth: vi.fn(),
  mockSetRestarting: vi.fn(),
  mockPauseNotif: vi.fn(),
  mockResumeNotif: vi.fn(),
  mockOnRefreshCheck: vi.fn(async () => null),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: mockT, lang: 'en_US' }),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'admin-1', username: 'admin', role: 'admin', mfa_enabled: false, passkey_count: 0 },
  }),
}))

vi.mock('react-hot-toast', () => ({
  default: Object.assign(vi.fn(), {
    error: mockToastError,
    success: vi.fn(),
  }),
}))

vi.mock('@/lib/notificationStore', () => ({
  pauseNotificationPolling: mockPauseNotif,
  resumeNotificationPolling: mockResumeNotif,
}))

vi.mock('@/lib/webauthnClient', () => ({
  getPasskeyAssertion: vi.fn(),
  isWebAuthnSupported: () => false,
}))

vi.mock('@/components/LoadingSpinner', () => ({
  __esModule: true,
  default: () => React.createElement('div', { 'data-testid': 'loading-spinner' }),
  PuffySpinnerVisual: () => React.createElement('div', { 'data-testid': 'puffy-spinner' }),
}))

vi.mock('framer-motion', () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => React.createElement(React.Fragment, null, children),
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement>) => {
      const domProps: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(props)) {
        if (!['initial', 'animate', 'exit', 'transition', 'whileHover', 'whileTap'].includes(k)) {
          domProps[k] = v
        }
      }
      return React.createElement('div', domProps, children)
    },
    button: ({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement>) => {
      const domProps: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(props)) {
        if (!['initial', 'animate', 'exit', 'transition', 'whileHover', 'whileTap'].includes(k)) {
          domProps[k] = v
        }
      }
      return React.createElement('button', domProps, children)
    },
  },
}))

vi.mock('@/lib/api', async () => {
  const reauthMod = await import('@/lib/reauth')
  return {
    securityApi: {
      reauth: mockSecurityReauth,
    },
    applySystemUpdate: (opts?: { stop_running_servers?: boolean }) =>
      reauthMod.withReauth(() => mockApplyTransport(opts)),
    applySystemUpdateZip: (payload: { upload_token: string; stop_running_servers?: boolean }) =>
      reauthMod.withReauth(() => mockApplyTransport(payload)),
    rollbackSystemUpdate: (opts?: { restore_db?: boolean; stop_running_servers?: boolean }) =>
      reauthMod.withReauth(() => mockApplyTransport(opts)),
    getSystemUpdateStatus: mockGetStatus,
    checkSystemHealth: mockCheckHealth,
    setSystemRestarting: mockSetRestarting,
  }
})

import ReauthModal from '@/components/ReauthModal'
import UpdateConfirmModal from '@/components/admin/update/UpdateConfirmModal'
import UpdateRestartOverlay from '@/components/admin/update/UpdateRestartOverlay'
import { useSystemUpdateExecution } from '@/hooks/useSystemUpdateExecution'
import { ReauthCancelledError, getReauthToken, isReauthCancelled, withReauth } from '@/lib/reauth'

function UpdateReauthTestHarness({ autoOpen = true }: { autoOpen?: boolean }) {
  const exec = useSystemUpdateExecution({
    isAdmin: true,
    onRefreshCheck: mockOnRefreshCheck,
  })

  React.useEffect(() => {
    if (autoOpen) {
      exec.openConfirmModal({
        kind: 'online',
        currentVersion: '0.0.2',
        targetVersion: '0.0.3',
      })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return React.createElement(
    React.Fragment,
    null,
    React.createElement(UpdateConfirmModal, {
      request: exec.confirmRequest,
      runningServersCount: 0,
      submitting: exec.phase === 'starting',
      onCancel: exec.closeConfirmModal,
      onConfirm: (opts) => void exec.executeConfirmed(opts),
    }),
    React.createElement(UpdateRestartOverlay, {
      phase: exec.phase,
      job: exec.job,
      restartElapsedSec: exec.restartElapsedSec,
      onDismissFailed: exec.dismissFailedOverlay,
      onManualReload: () => void exec.triggerManualReload(),
    }),
    React.createElement(ReauthModal),
  )
}

async function flushMicrotasks(rounds = 4): Promise<void> {
  for (let i = 0; i < rounds; i += 1) {
    await act(async () => {
      await Promise.resolve()
    })
  }
}

function setInputValue(input: HTMLInputElement, value: string): void {
  const nativeSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
  nativeSetter?.call(input, value)
  input.dispatchEvent(new Event('input', { bubbles: true }))
  input.dispatchEvent(new Event('change', { bubbles: true }))
}

describe('SystemUpdateAndReauthFlow', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
    getReauthToken()
    mockGetStatus.mockResolvedValue({
      status: 'idle',
      mode: null,
      task_id: null,
      notification_id: null,
      current_version: '0.0.2',
      target_version: '0.0.3',
      progress: 0,
      step: null,
      detail: '',
      error: null,
      rolled_back: false,
      updated_at: null,
    })
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    vi.useRealTimers()
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('rejects with original 403 immediately when no ReauthModal is mounted', async () => {
    const err403 = { response: { status: 403, data: { detail: 'i18n:auth.reauth_required' } } }
    await expect(withReauth(() => Promise.reject(err403))).rejects.toBe(err403)
  })

  it('renders ReauthModal in Portal above UpdateConfirmModal and starts update after reauth', async () => {
    mockApplyTransport.mockImplementation(async () => {
      const tok = getReauthToken()
      if (!tok) {
        throw { response: { status: 403, data: { detail: 'i18n:auth.reauth_required' } } }
      }
      return {
        status: 'started',
        mode: 'online',
        task_id: 'task-1',
        notification_id: 'notif-1',
        current_version: '0.0.2',
        target_version: '0.0.3',
      }
    })
    mockSecurityReauth.mockResolvedValue({ data: { reauth_token: 'reauth-ok-token' } })

    await act(async () => {
      root.render(React.createElement(UpdateReauthTestHarness))
    })

    const confirmBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('update.confirm.execute_update_btn'),
    )
    expect(confirmBtn).toBeDefined()

    await act(async () => {
      confirmBtn?.click()
    })
    await flushMicrotasks()

    // EN: ReauthModal must render inside document.body via Portal at z-[10020] above UpdateConfirmModal (z-[10000]).
    // JA: ReauthModal が Portal により z-[10020] で document.body 直下に描画されることを検証する。
    const reauthDialog = Array.from(document.body.children).find((el) =>
      el.matches?.('[role="dialog"]') || el.querySelector?.('[role="dialog"]'),
    ) as HTMLElement | undefined
    const dialogEl = reauthDialog?.matches?.('[role="dialog"]')
      ? reauthDialog
      : (reauthDialog?.querySelector('[role="dialog"]') as HTMLElement | null)
    expect(dialogEl).not.toBeNull()
    expect(dialogEl?.className).toContain('z-[10020]')
    expect(mockSetRestarting).not.toHaveBeenCalledWith(true)

    const pwInput = dialogEl?.querySelector('input[type="password"]') as HTMLInputElement | null
    expect(pwInput).not.toBeNull()
    await act(async () => {
      if (pwInput) setInputValue(pwInput, 'AdminSecret123!')
    })

    const form = dialogEl?.querySelector('form')
    await act(async () => {
      form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    await flushMicrotasks()

    expect(mockSecurityReauth).toHaveBeenCalledWith('AdminSecret123!', undefined)
    expect(mockApplyTransport).toHaveBeenCalledTimes(2)
    expect(mockSetRestarting).toHaveBeenCalledWith(true)
    expect(mockPauseNotif).toHaveBeenCalled()
    expect(mockToastError).not.toHaveBeenCalled()
    expect(container.textContent).toContain('update.progress.running_update_title')
  })

  it('restores confirm modal without error toast when ReauthModal is cancelled via button, Escape, or backdrop', async () => {
    const err403 = { response: { status: 403, data: { detail: 'i18n:auth.reauth_required' } } }
    mockApplyTransport.mockRejectedValue(err403)

    await act(async () => {
      root.render(React.createElement(UpdateReauthTestHarness))
    })

    const triggerAndGetDialog = async () => {
      const btn = Array.from(container.querySelectorAll('button')).find((b) =>
        b.textContent?.includes('update.confirm.execute_update_btn'),
      )
      await act(async () => {
        btn?.click()
      })
      await flushMicrotasks()
      return document.body.querySelector('[role="dialog"]') as HTMLElement | null
    }

    // 1. Explicit Cancel button
    let dialog = await triggerAndGetDialog()
    expect(dialog).not.toBeNull()
    const cancelBtn = Array.from(dialog?.querySelectorAll('button') || []).find((b) =>
      b.textContent?.includes('common.cancel'),
    )
    await act(async () => {
      cancelBtn?.click()
    })
    await flushMicrotasks()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(mockToastError).not.toHaveBeenCalled()
    expect(mockSetRestarting).not.toHaveBeenCalledWith(true)
    expect(container.textContent).toContain('update.confirm.execute_update_btn')

    // 2. Escape key
    dialog = await triggerAndGetDialog()
    expect(dialog).not.toBeNull()
    await act(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    })
    await flushMicrotasks()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(mockToastError).not.toHaveBeenCalled()

    // 3. Backdrop click
    dialog = await triggerAndGetDialog()
    expect(dialog).not.toBeNull()
    await act(async () => {
      dialog?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })
    await flushMicrotasks()
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(mockToastError).not.toHaveBeenCalled()
    expect(isReauthCancelled(new ReauthCancelledError())).toBe(true)
  })

  it('transitions to restarting health checks when status poll observes fast-restart idle state', async () => {
    vi.useFakeTimers()
    mockApplyTransport.mockResolvedValue({
      status: 'started',
      mode: 'online',
      task_id: 'task-fast',
      notification_id: 'notif-fast',
      current_version: '0.0.2',
      target_version: '0.0.3',
    })
    mockGetStatus
      .mockResolvedValueOnce({
        status: 'idle',
        mode: null,
        task_id: null,
        notification_id: null,
        current_version: '0.0.2',
        target_version: '0.0.3',
        progress: 0,
        step: null,
        detail: '',
        error: null,
        rolled_back: false,
        updated_at: null,
      })
    mockCheckHealth.mockResolvedValue({ status: 'ok', ready: true, version: '0.0.3' })

    await act(async () => {
      root.render(React.createElement(UpdateReauthTestHarness))
    })

    const confirmBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('update.confirm.execute_update_btn'),
    )
    await act(async () => {
      confirmBtn?.click()
    })
    await flushMicrotasks()
    expect(container.textContent).toContain('update.progress.running_update_title')

    await act(async () => {
      await vi.advanceTimersByTimeAsync(700)
    })
    expect(container.textContent).toContain('update.progress.restarting_message')

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2600)
    })
    expect(mockCheckHealth).toHaveBeenCalled()
  })

  it('keeps verify_checksum in stage 2 and displays auto_rolling_back_notice during auto_rollback', async () => {
    const baseJob = {
      status: 'running' as const,
      mode: 'online' as const,
      task_id: 't1',
      notification_id: 'n1',
      current_version: '0.0.2',
      target_version: '0.0.3',
      progress: 38,
      step: 'verify_checksum',
      detail: 'Verifying SHA-256',
      error: null,
      rolled_back: false,
      updated_at: '2026-12-15T00:00:00Z',
    }

    await act(async () => {
      root.render(
        React.createElement(UpdateRestartOverlay, {
          phase: 'running',
          job: baseJob,
          restartElapsedSec: 0,
          onDismissFailed: vi.fn(),
          onManualReload: vi.fn(),
        }),
      )
    })

    const itemsChecksum = Array.from(container.querySelectorAll('ol li'))
    expect(itemsChecksum[0]?.className).toContain('emerald')
    expect(itemsChecksum[1]?.className).toContain('emerald')
    expect(itemsChecksum[2]?.className).toContain('blue')
    expect(container.textContent).not.toContain('update.progress.auto_rolling_back_notice')

    await act(async () => {
      root.render(
        React.createElement(UpdateRestartOverlay, {
          phase: 'running',
          job: { ...baseJob, progress: 90, step: 'auto_rollback' },
          restartElapsedSec: 0,
          onDismissFailed: vi.fn(),
          onManualReload: vi.fn(),
        }),
      )
    })

    const itemsRollback = Array.from(container.querySelectorAll('ol li'))
    expect(itemsRollback[2]?.className).toContain('emerald')
    expect(itemsRollback[3]?.className).toContain('blue')
    expect(container.textContent).toContain('update.progress.auto_rolling_back_notice')
  })
})

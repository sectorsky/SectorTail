// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying AuthContext skipMfa completes optional MFA skip, persists dismissal,
 *     populates authenticated user state from /auth/me, and surfaces errors instead of clearing login blindly.
 * JA: AuthContext の skipMfa が任意 MFA スキップ・非表示設定・/auth/me 検証を順番に実行し、
 *     検証失敗時に無条件遷移せず例外を送出することを検証する単体テスト。
 */
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockMe, mockMfaSkip, mockMfaDismiss, mockClearAuthCookie } = vi.hoisted(() => ({
  mockMe: vi.fn(),
  mockMfaSkip: vi.fn(),
  mockMfaDismiss: vi.fn(),
  mockClearAuthCookie: vi.fn(),
}))

vi.mock('@/lib/api', () => ({
  authApi: {
    login: vi.fn(),
    me: mockMe,
    logout: vi.fn(),
    mfaVerify: vi.fn(),
    mfaBootstrap: vi.fn(),
    mfaSkip: mockMfaSkip,
    mfaDismiss: mockMfaDismiss,
  },
  clearAuthCookie: mockClearAuthCookie,
}))

import { AuthProvider, useAuth, type AuthUser } from '@/contexts/AuthContext'

type AuthCtxValue = ReturnType<typeof useAuth>

const SAMPLE_USER: AuthUser = {
  id: 'u-1',
  username: 'admin',
  display_name: 'Administrator',
  role: 'admin',
  is_active: true,
  status: 'active',
  permission_level: 1,
  language_preference: 'ja_JP',
  mfa_enabled: false,
  mfa_policy: 'optional',
  mfa_setup_dismissed: false,
  must_change_password: false,
}

describe('AuthContext skipMfa flow', () => {
  let container: HTMLDivElement
  let root: Root
  let capturedCtx: AuthCtxValue | null

  beforeEach(async () => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
    capturedCtx = null
    mockMe.mockRejectedValueOnce({ response: { status: 401 } })

    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)

    function Probe() {
      capturedCtx = useAuth()
      return null
    }

    await act(async () => {
      root.render(React.createElement(AuthProvider, null, React.createElement(Probe)))
    })
  })

  afterEach(async () => {
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('calls mfaSkip then verifies /auth/me and sets authenticated user', async () => {
    mockMfaSkip.mockResolvedValueOnce({ data: { access_token: 'jwt-ok', token_type: 'bearer' } })
    mockMe.mockResolvedValueOnce({ data: SAMPLE_USER })

    expect(capturedCtx?.isLoading).toBe(false)
    expect(capturedCtx?.user).toBeNull()

    let returned: AuthUser | undefined
    await act(async () => {
      returned = await capturedCtx!.skipMfa('pending-tok-1', false)
    })

    expect(mockMfaDismiss).not.toHaveBeenCalled()
    expect(mockMfaSkip).toHaveBeenCalledWith('pending-tok-1')
    expect(mockMe).toHaveBeenCalledTimes(2)
    expect(returned).toEqual(SAMPLE_USER)
    expect(capturedCtx?.user).toEqual(SAMPLE_USER)
  })

  it('persists mfaDismiss when requested before completing mfaSkip', async () => {
    const dismissedUser = { ...SAMPLE_USER, mfa_setup_dismissed: true }
    mockMfaDismiss.mockResolvedValueOnce({ data: { message: 'i18n:mfa.setup_dismissed' } })
    mockMfaSkip.mockResolvedValueOnce({ data: { access_token: 'jwt-ok', token_type: 'bearer' } })
    mockMe.mockResolvedValueOnce({ data: dismissedUser })

    let returned: AuthUser | undefined
    await act(async () => {
      returned = await capturedCtx!.skipMfa('pending-tok-2', true)
    })

    expect(mockMfaDismiss).toHaveBeenCalledWith('pending-tok-2')
    expect(mockMfaSkip).toHaveBeenCalledWith('pending-tok-2')
    expect(returned?.mfa_setup_dismissed).toBe(true)
    expect(capturedCtx?.user?.mfa_setup_dismissed).toBe(true)
  })

  it('throws and keeps user null when /auth/me verification fails after mfaSkip', async () => {
    mockMfaSkip.mockResolvedValueOnce({ data: { access_token: 'jwt-ok', token_type: 'bearer' } })
    mockMe.mockRejectedValueOnce(Object.assign(new Error('Unauthorized'), { response: { status: 401 } }))

    let caughtError: unknown = null
    await act(async () => {
      try {
        await capturedCtx!.skipMfa('pending-tok-3', false)
      } catch (err) {
        caughtError = err
      }
    })

    expect(caughtError).toBeTruthy()
    expect(capturedCtx?.user).toBeNull()
  })
})

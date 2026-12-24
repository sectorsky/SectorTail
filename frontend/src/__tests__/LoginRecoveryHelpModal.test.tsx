// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying LoginRecoveryHelpModal renders safely without API calls or secret leaks.
 * JA: LoginRecoveryHelpModal が API 通信や内部情報漏洩なしに手順モーダルを開閉表示することを検証する単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockT, mockOnClose } = vi.hoisted(() => ({
  mockT: (k: string) => k,
  mockOnClose: vi.fn(),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: mockT, lang: 'en_US' }),
}))

vi.mock('framer-motion', () => ({
  AnimatePresence: ({ children }: { children: React.ReactNode }) => React.createElement(React.Fragment, null, children),
  motion: {
    div: ({ children, ...props }: React.HTMLAttributes<HTMLDivElement>) => {
      const domProps: Record<string, unknown> = {}
      for (const [k, v] of Object.entries(props)) {
        if (!['initial', 'animate', 'exit', 'transition'].includes(k)) {
          domProps[k] = v
        }
      }
      return React.createElement('div', domProps, children)
    },
  },
}))

import LoginRecoveryHelpModal from '@/components/auth/LoginRecoveryHelpModal'

describe('LoginRecoveryHelpModal', () => {
  let container: HTMLDivElement
  let root: Root
  let fetchSpy: ReturnType<typeof vi.fn>

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    vi.clearAllMocks()
    fetchSpy = vi.fn()
    vi.stubGlobal('fetch', fetchSpy)
    container = document.createElement('div')
    document.body.appendChild(container)
    root = createRoot(container)
  })

  afterEach(async () => {
    vi.unstubAllGlobals()
    await act(async () => {
      root.unmount()
    })
    container.remove()
  })

  it('renders nothing when closed and shows host recovery commands without API requests when open', async () => {
    await act(async () => {
      root.render(React.createElement(LoginRecoveryHelpModal, { open: false, onClose: mockOnClose }))
    })
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()

    await act(async () => {
      root.render(React.createElement(LoginRecoveryHelpModal, { open: true, onClose: mockOnClose }))
    })
    const dialog = document.body.querySelector('[role="dialog"]')
    expect(dialog).not.toBeNull()
    expect(dialog?.textContent).toContain('login.recovery_modal.title')
    expect(dialog?.textContent).toContain('sudo ./recover-admin.sh')
    expect(dialog?.textContent).toContain('docker compose exec sectortail ./recover-admin.sh')
    expect(dialog?.textContent).toContain('recover-admin.bat')
    expect(dialog?.textContent).toContain('data/RESET_ADMIN_REQUEST')
    expect(dialog?.textContent).not.toContain('/opt/sectortail')
    expect(fetchSpy).not.toHaveBeenCalled()

    const docLink = dialog?.querySelector('a')
    expect(docLink?.getAttribute('href')).toBe(
      'https://github.com/sectorsky/SectorTail/blob/main/docs/en/admin-recovery.md'
    )
  })

  it('invokes onClose when close button or Escape key is triggered', async () => {
    await act(async () => {
      root.render(React.createElement(LoginRecoveryHelpModal, { open: true, onClose: mockOnClose }))
    })
    const buttons = document.body.querySelectorAll('button')
    expect(buttons.length).toBeGreaterThanOrEqual(2)
    await act(async () => {
      buttons[buttons.length - 1]?.click()
    })
    expect(mockOnClose).toHaveBeenCalledTimes(1)

    await act(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    })
    expect(mockOnClose).toHaveBeenCalledTimes(2)
  })
})

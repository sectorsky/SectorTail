// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Component unit tests verifying PasskeyManagerCard, SsoLinksCard, and LoginAlternativeMethods rendering.
 * JA: PasskeyManagerCard、SsoLinksCard、および LoginAlternativeMethods コンポーネントの描画単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { mockT, mockListMine, mockGetMyLinks, mockListPublicProviders } = vi.hoisted(() => ({
  mockT: (k: string, params?: Record<string, unknown>) => (params ? `${k} ${Object.values(params).join(' ')}` : k),
  mockListMine: vi.fn(),
  mockGetMyLinks: vi.fn(),
  mockListPublicProviders: vi.fn(),
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: mockT }),
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 'u1', username: 'admin', must_change_password: false, passkey_count: 1 },
    refreshUser: vi.fn().mockResolvedValue(null),
  }),
}))

vi.mock('@/contexts/SettingsContext', () => ({ useAppSettings: () => ({ formatDateTZ: (iso: string) => iso }) }))

vi.mock('@/lib/api/passkeys', () => ({
  passkeysApi: {
    listMine: mockListMine,
    registerOptions: vi.fn(),
    registerVerify: vi.fn(),
    rename: vi.fn(),
    remove: vi.fn(),
    loginOptions: vi.fn(),
    loginVerify: vi.fn(),
  },
}))

vi.mock('@/lib/api/sso', () => ({
  ssoApi: {
    getMyLinks: mockGetMyLinks,
    listPublicProviders: mockListPublicProviders,
    authorize: vi.fn(),
    unlink: vi.fn(),
  },
}))

vi.mock('@/lib/webauthnClient', () => ({
  isWebAuthnSupported: () => true,
  createPasskeyCredential: vi.fn(),
  getPasskeyAssertion: vi.fn(),
}))

import LoginAlternativeMethods from '@/components/auth/LoginAlternativeMethods'
import PasskeyManagerCard from '@/components/security/PasskeyManagerCard'
import SsoLinksCard from '@/components/security/SsoLinksCard'

describe('Passkey & SSO security UI components', () => {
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

  it('renders enrolled passkeys and ES256 algorithm badge', async () => {
    mockListMine.mockResolvedValueOnce({
      data: [
        {
          id: 'pk-1',
          label: 'Laptop Touch ID',
          cose_alg: -7,
          aaguid: '00000000-0000-0000-0000-000000000000',
          backup_eligible: true,
          backup_state: false,
          transports: ['internal'],
          created_at: '2026-12-06T00:00:00Z',
          last_used_at: null,
        },
      ],
    })

    await act(async () => {
      root.render(React.createElement(PasskeyManagerCard))
    })

    expect(container.textContent).toContain('Laptop Touch ID')
    expect(container.textContent).toContain('ES256')
  })

  it('renders linked and unlinked SSO providers safely', async () => {
    mockGetMyLinks.mockResolvedValueOnce({
      data: {
        providers: [
          {
            slug: 'google',
            display_name: 'Google SSO',
            preset: 'google',
            linked: true,
            link: {
              id: 'l-1',
              provider_id: 'p-1',
              provider_slug: 'google',
              provider_name: 'Google SSO',
              preset: 'google',
              subject: 'g-123',
              provider_username: 'alice',
              provider_email: 'alice@example.com',
              linked_at: '2026-12-06T00:00:00Z',
              last_login_at: null,
            },
          },
          {
            slug: 'github',
            display_name: 'GitHub',
            preset: 'github',
            linked: false,
            link: null,
          },
        ],
        links: [],
      },
    })

    await act(async () => {
      root.render(React.createElement(SsoLinksCard))
    })

    expect(container.textContent).toContain('Google SSO')
    expect(container.textContent).toContain('alice')
    expect(container.textContent).toContain('GitHub')
  })

  it('renders Passkey login and SSO provider buttons on login screen', async () => {
    mockListPublicProviders.mockResolvedValueOnce({
      data: [{ slug: 'authentik', display_name: 'Authentik', preset: 'oidc' }],
    })

    await act(async () => {
      root.render(
        React.createElement(LoginAlternativeMethods, {
          nextPath: '/dashboard',
          onSignedIn: vi.fn(),
        }),
      )
    })

    expect(container.textContent).toContain('auth.passkey.login_btn')
    expect(container.textContent).toContain('auth.sso.sign_in_with')
  })
})

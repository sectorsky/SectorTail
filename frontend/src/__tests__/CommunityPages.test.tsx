// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests for SupportPageView, ContributorsPageView, and ContributorAvatar graceful icon fallback.
 * JA: SupportPageView・ContributorsPageView・ContributorAvatar（アイコン欠落／失敗時フォールバック）の単体テスト。
 */

import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({
    lang: 'en_US',
    t: (k: string, params?: Record<string, string | number>) =>
      params && 'count' in params ? `${k}:${params.count}` : k,
  }),
}))

vi.mock('next/link', () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

import ContributorAvatar from '@/components/community/ContributorAvatar'
import ContributorsPageView from '@/components/community/ContributorsPageView'
import SupportPageView from '@/components/community/SupportPageView'

describe('Community pages and ContributorAvatar', () => {
  let container: HTMLDivElement
  let root: Root
  const originalFetch = global.fetch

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
    global.fetch = originalFetch
    vi.restoreAllMocks()
  })

  it('renders fallback initial badge when avatar is missing or fails to load', async () => {
    await act(async () => {
      root.render(<ContributorAvatar name="SectorFan" avatar="" />)
    })
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toContain('S')

    await act(async () => {
      root.render(<ContributorAvatar name="Mina" avatar="https://example.com/broken.png" />)
    })
    const img = container.querySelector('img')
    expect(img).not.toBeNull()

    await act(async () => {
      img?.dispatchEvent(new Event('error'))
    })
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toContain('M')
  })

  it('renders SupportPageView channels and GitHub Sponsors link from /api/community/support', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        title: { en: 'Support SectorTail' },
        subtitle: { en: 'Open-source panel' },
        intro: { en: 'Help sustain development.' },
        channels: [
          {
            id: 'github-sponsors',
            name: { en: 'GitHub Sponsors' },
            description: { en: 'Sponsor directly on GitHub.' },
            url: 'https://github.com/sponsors/sectorsky',
            badge: { en: 'Official' },
            primary: true,
          },
        ],
        usage_items: [{ en: 'Multi-OS testing' }],
        recognition_note: { en: 'Listed on Contributors page.' },
      }),
    }) as unknown as typeof fetch

    await act(async () => {
      root.render(<SupportPageView />)
    })

    expect(container.textContent).toContain('Support SectorTail')
    expect(container.textContent).toContain('GitHub Sponsors')
    expect(container.textContent).toContain('Multi-OS testing')
    const sponsorLink = container.querySelector('a[href="https://github.com/sponsors/sectorsky"]')
    expect(sponsorLink).not.toBeNull()
  })

  it('renders welcoming empty state when contributors list is empty and supports populated cards + filters', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        title: { en: 'Contributors & Sponsors' },
        subtitle: { en: 'Thank you!' },
        privacy_note: { en: 'Opt-out anytime.' },
        contributors: [],
      }),
    }) as unknown as typeof fetch

    await act(async () => {
      root.render(<ContributorsPageView />)
    })

    expect(container.textContent).toContain('community.contributors_empty_title')
    expect(container.querySelector('a[href="https://github.com/sponsors/sectorsky"]')).not.toBeNull()

    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        title: { en: 'Contributors & Sponsors' },
        subtitle: { en: 'Thank you!' },
        privacy_note: { en: 'Opt-out anytime.' },
        contributors: [
          {
            id: 'c1',
            name: 'Alice',
            avatar: '',
            url: 'https://github.com/alice',
            categories: ['sponsor'],
            note: { en: 'Monthly sponsor' },
          },
          {
            id: 'c2',
            name: 'Kenji',
            avatar: '/images/icon-pwa.svg',
            url: '',
            categories: ['issue'],
            note: { en: 'Reported proxy issue' },
          },
        ],
      }),
    }) as unknown as typeof fetch

    await act(async () => {
      root.render(<ContributorsPageView key="populated" />)
    })

    expect(container.textContent).toContain('Alice')
    expect(container.textContent).toContain('Kenji')
    expect(container.querySelectorAll('article').length).toBe(2)

    const issueFilterBtn = Array.from(container.querySelectorAll('button')).find((b) =>
      b.textContent?.includes('community.contributors_filter_issue'),
    )
    expect(issueFilterBtn).toBeDefined()
    await act(async () => {
      issueFilterBtn?.click()
    })
    expect(container.querySelectorAll('article').length).toBe(1)
    expect(container.textContent).toContain('Kenji')
    expect(container.textContent).not.toContain('Alice')
  })
})

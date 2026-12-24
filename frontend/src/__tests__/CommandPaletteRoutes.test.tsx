// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying sidebar and command palette destinations resolve to real App Router pages
 *     and respect per-route permission gating.
 * JA: サイドバーおよびコマンドパレットの全遷移先が実在する App Router ページへ解決され、
 *     権限制御が正しく機能することを検証する単体テスト。
 */
import fs from 'node:fs'
import path from 'node:path'
import React, { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { pushMock, serverListMock, authHolder } = vi.hoisted(() => ({
  pushMock: vi.fn(),
  serverListMock: vi.fn(),
  authHolder: {
    user: { id: 'u1', role: 'admin' as string },
    hasPermission: (() => true) as (perm: string) => boolean,
    hasServerPermission: (() => true) as (perm: string, serverId: string) => boolean,
  },
}))

vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: pushMock }),
  usePathname: () => '/dashboard',
}))

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => authHolder,
}))

vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({
    t: (key: string) => {
      const labels: Record<string, string> = {
        'command_palette.title': 'Quick Jump',
        'command_palette.placeholder': 'Search...',
        'command_palette.empty': 'Empty',
        'command_palette.hint_arrows': 'Hint',
        'command_palette.category_page': 'Page',
        'command_palette.category_server': 'Server',
        'server_tabs.overview': 'Overview',
        'server_tabs.console': 'Console',
        'server_tabs.logs': 'Past logs',
        'server_tabs.files': 'Files',
        'server_tabs.mods': 'Mods & plugins',
        'server_tabs.backup': 'Backups',
        'server_tabs.settings': 'Settings',
        'nav.analytics': 'Analytics',
        'nav.alerts': 'Notification rules',
        'nav.alias.alerts': 'Alert rules',
        'common.close': 'Close',
      }
      return labels[key] ?? key
    },
  }),
}))

vi.mock('@/lib/api', () => ({
  isDocumentHidden: () => false,
  serverApi: {
    list: () => serverListMock(),
  },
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

import CommandPaletteModal from '@/components/layout/CommandPaletteModal'
import {
  NOTICE_TABS,
  PRIMARY_NAV,
  SECONDARY_PAGES,
  SERVER_DESTINATIONS,
  SETTINGS_GROUPS,
  findActivePrimary,
  findActiveServerTab,
  resolveServerDestinationHref,
  visiblePrimaryNav,
  visibleServerTabs,
  visibleSettingsGroups,
} from '@/components/layout/navConfig'
import { setServerListOwner } from '@/lib/serverListStore'

/**
 * EN: Recursively collect App Router page paths defined under frontend/src/app.
 * JA: frontend/src/app 配下の page.tsx から実在する App Router パス集合を再帰収集する。
 */
function collectActualAppRoutes(appDir: string): Set<string> {
  const routes = new Set<string>()
  const walk = (dir: string) => {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const fullPath = path.join(dir, entry.name)
      if (entry.isDirectory()) {
        walk(fullPath)
      } else if (entry.name === 'page.tsx') {
        const rel = path.relative(appDir, path.dirname(fullPath)).replace(/\\/g, '/')
        routes.add(rel === '' || rel === '.' ? '/' : `/${rel}`)
      }
    }
  }
  walk(appDir)
  return routes
}

/**
 * EN: Update a React-controlled text input value and dispatch input/change events.
 * JA: React 制御下の input 要素へ値を設定し、input および change イベントを発火させる。
 */
async function setInputValue(input: HTMLInputElement, value: string): Promise<void> {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set
  await act(async () => {
    setter?.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
    input.dispatchEvent(new Event('change', { bubbles: true }))
  })
}

async function flushAsync(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => window.setTimeout(resolve, 40))
    await Promise.resolve()
    await Promise.resolve()
  })
}

function findButtonByText(container: HTMLElement, text: string): HTMLButtonElement | undefined {
  return Array.from(container.querySelectorAll('button')).find((btn) => btn.textContent?.includes(text))
}

describe('sidebar & command palette route integrity', () => {
  let container: HTMLDivElement
  let root: Root

  beforeEach(() => {
    ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
    pushMock.mockReset()
    serverListMock.mockReset()
    serverListMock.mockResolvedValue({
      data: [{ id: 'srv-1', name: 'Survival', status: 'running' }],
    })
    authHolder.user = { id: 'u1', role: 'admin' }
    authHolder.hasServerPermission = () => true
    setServerListOwner(null)
    authHolder.hasPermission = () => true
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

  it('maps every navigation destination to a real page.tsx', () => {
    const actualRoutes = collectActualAppRoutes(path.resolve(__dirname, '../app'))
    const items = [...PRIMARY_NAV, ...NOTICE_TABS, ...SECONDARY_PAGES, ...SETTINGS_GROUPS.flatMap((group) => group.items)]
    for (const item of items) {
      expect(actualRoutes.has(item.href), `Missing route: ${item.href}`).toBe(true)
    }
    for (const destination of SERVER_DESTINATIONS) {
      const href = resolveServerDestinationHref(destination, 'demo-id')
      expect(actualRoutes.has(href.split('?')[0].replace('demo-id', '[id]')), `Missing server route: ${href}`).toBe(true)
    }
  })

  it('reaches every signed-in page from the navigation', () => {
    const reachable = new Set([
      ...[...PRIMARY_NAV, ...NOTICE_TABS, ...SECONDARY_PAGES, ...SETTINGS_GROUPS.flatMap((group) => group.items)].map((item) => item.href),
      ...SERVER_DESTINATIONS.map((item) => `/servers/[id]${item.suffix}`),
    ])
    // EN: Opened from another page's content, or shown outside the signed-in area.
    // JA: 他の画面の内容から開く画面と、ログイン前後の処理で表示する画面。
    const elsewhere = ['/', '/~offline', '/auth/sso/callback', '/oauth/callback', '/alerts/incidents/[id]', '/servers/[id]/edit', '/servers/[id]/automation/test', '/admin/automation/test',
      '/server-groups/[groupId]', '/server-groups/[groupId]/automation', '/server-groups/[groupId]/automation/test']
    const missing = [...collectActualAppRoutes(path.resolve(__dirname, '../app'))].filter((route) => !reachable.has(route) && !elsewhere.includes(route))
    expect(missing).toEqual([])
  })

  it('shows only what a limited account may open', () => {
    const only = (...keys: string[]) => (perm: string) => keys.includes(perm)
    const hrefs = (perms: string[]) => visiblePrimaryNav(false, only(...perms)).map((item) => item.href)
    expect(hrefs(['menu.dashboard.read', 'menu.servers.read'])).toEqual(['/dashboard', '/servers', '/settings'])
    expect(hrefs(['menu.alerts.read'])).toEqual(['/alerts/incidents', '/settings'])
    expect(visibleSettingsGroups(false, only()).flatMap((group) => group.items.map((item) => item.href))).toEqual(['/security', '/support', '/contributors'])
    expect(visibleSettingsGroups(false, only('user.read')).flatMap((group) => group.items.map((item) => item.href))).toContain('/admin/users')

    const tabs = (type: string, allowed: string[]) =>
      visibleServerTabs('s1', type, () => true, (perm) => allowed.includes(perm)).map((tab) => tab.key)
    expect(tabs('paper', ['server.read', 'server.file.read'])).toEqual(['overview', 'mods', 'files'])
    expect(tabs('viaproxy', ['server.read', 'server.file.read'])).toEqual(['overview', 'files'])
    expect(tabs('velocity', ['server.read', 'server.file.read'])).toEqual(['overview', 'mods', 'files'])
  })

  it('keeps the right destination highlighted on nested pages', () => {
    expect(findActivePrimary('/admin/users')).toBe('settings')
    expect(findActivePrimary('/server-groups/g/automation')).toBe('servers')
    expect(findActivePrimary('/alerts/incidents/7')).toBe('notices')
    expect(findActivePrimary('/files')).toBe('servers')
    expect(findActiveServerTab('/servers/s1', 's1')).toBe('overview')
    expect(findActiveServerTab('/servers/s1/logs', 's1')).toBe('console')
    expect(findActiveServerTab('/servers/s1/automation/test', 's1')).toBe('automation')
  })

  it('finds a renamed page by its former name', async () => {
    await act(async () => {
      root.render(React.createElement(CommandPaletteModal, { open: true, onClose: vi.fn() }))
    })
    await flushAsync()
    await setInputValue(container.querySelector('input[type="text"]') as HTMLInputElement, 'alert rules')
    expect(findButtonByText(container, 'Notification rules')).toBeDefined()
  })

  it('navigates Backups to /servers/[id]/backup and Analytics to /analytics?server=[id]', async () => {
    const onClose = vi.fn()
    await act(async () => {
      root.render(React.createElement(CommandPaletteModal, { open: true, onClose }))
    })
    await flushAsync()
    expect(serverListMock).toHaveBeenCalledTimes(1)

    const input = container.querySelector('input[type="text"]') as HTMLInputElement
    expect(input).not.toBeNull()
    await setInputValue(input, 'Survival')

    expect(container.textContent).not.toContain('/servers/srv-1/backups')
    expect(container.textContent).not.toContain('/servers/srv-1/metrics')
    expect(container.textContent).toContain('/servers/srv-1/backup')
    expect(container.textContent).toContain('/analytics?server=srv-1')

    const backupsBtn = findButtonByText(container, 'Survival — Backups')
    expect(backupsBtn).toBeDefined()
    await act(async () => {
      backupsBtn?.click()
    })
    expect(pushMock).toHaveBeenCalledWith('/servers/srv-1/backup')

    pushMock.mockReset()
    const metricsBtn = findButtonByText(container, 'Survival — Analytics')
    expect(metricsBtn).toBeDefined()
    await act(async () => {
      metricsBtn?.click()
    })
    expect(pushMock).toHaveBeenCalledWith('/analytics?server=srv-1')
  })

  it('hides the server Analytics entry when non-admin lacks menu.metrics.read', async () => {
    authHolder.user = { id: 'u2', role: 'user' }
    authHolder.hasPermission = (perm: string) => perm === 'menu.servers.read'

    await act(async () => {
      root.render(React.createElement(CommandPaletteModal, { open: true, onClose: vi.fn() }))
    })
    await flushAsync()

    const input = container.querySelector('input[type="text"]') as HTMLInputElement
    await setInputValue(input, 'Survival')

    expect(findButtonByText(container, 'Survival — Backups')).toBeDefined()
    expect(findButtonByText(container, 'Survival — Analytics')).toBeUndefined()
  })
})

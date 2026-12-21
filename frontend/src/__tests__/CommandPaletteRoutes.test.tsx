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
    user: { role: 'admin' as string },
    hasPermission: (() => true) as (perm: string) => boolean,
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
        'command_palette.category_admin': 'Admin',
        'command_palette.category_server': 'Server',
        'command_palette.server_overview': 'Overview',
        'command_palette.server_console': 'Console',
        'command_palette.server_logs': 'Logs',
        'command_palette.server_files': 'Files',
        'command_palette.server_mods': 'Mods/Plugins',
        'command_palette.server_backups': 'Backups',
        'command_palette.server_settings': 'Settings',
        'command_palette.server_metrics': 'Metrics',
        'nav.admin_section': 'Admin',
        'common.close': 'Close',
      }
      return labels[key] ?? key
    },
  }),
}))

vi.mock('@/lib/api', () => ({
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
  ADMIN_NAV_GROUPS,
  NAV_ITEMS,
  SERVER_SUBROUTES,
  resolveServerSubrouteHref,
} from '@/components/layout/sidebarNavConfig'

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
    authHolder.user = { role: 'admin' }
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

  it('maps every NAV_ITEMS, ADMIN_NAV_GROUPS, and SERVER_SUBROUTES destination to a real page.tsx', () => {
    const appDir = path.resolve(__dirname, '../app')
    const actualRoutes = collectActualAppRoutes(appDir)

    const normalizeRoute = (href: string) => href.split('?')[0].replace(/demo-id/g, '[id]')

    for (const item of NAV_ITEMS) {
      expect(actualRoutes.has(item.href), `Missing NAV_ITEMS route: ${item.href}`).toBe(true)
    }
    for (const group of ADMIN_NAV_GROUPS) {
      for (const item of group.items) {
        expect(actualRoutes.has(item.href), `Missing ADMIN_NAV_GROUPS route: ${item.href}`).toBe(true)
      }
    }
    for (const sub of SERVER_SUBROUTES) {
      const resolved = resolveServerSubrouteHref(sub, 'demo-id')
      const normalized = normalizeRoute(resolved)
      expect(
        actualRoutes.has(normalized),
        `Missing SERVER_SUBROUTES target: ${resolved} (normalized: ${normalized})`,
      ).toBe(true)
    }
  })

  it('navigates Backups to /servers/[id]/backup and Metrics to /analytics?server=[id]', async () => {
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
    const metricsBtn = findButtonByText(container, 'Survival — Metrics')
    expect(metricsBtn).toBeDefined()
    await act(async () => {
      metricsBtn?.click()
    })
    expect(pushMock).toHaveBeenCalledWith('/analytics?server=srv-1')
  })

  it('hides server Metrics command entry when non-admin lacks menu.metrics.read', async () => {
    authHolder.user = { role: 'user' }
    authHolder.hasPermission = (perm: string) => perm === 'menu.servers.read'

    await act(async () => {
      root.render(React.createElement(CommandPaletteModal, { open: true, onClose: vi.fn() }))
    })
    await flushAsync()

    const input = container.querySelector('input[type="text"]') as HTMLInputElement
    await setInputValue(input, 'Survival')

    expect(findButtonByText(container, 'Survival — Backups')).toBeDefined()
    expect(findButtonByText(container, 'Survival — Metrics')).toBeUndefined()
  })
})

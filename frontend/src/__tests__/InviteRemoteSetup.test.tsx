// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that every way to join from another place is offered, including a port the user forwarded by hand.
 * JA: 離れた場所から参加する方法が、自分でポート開放した場合も含めてすべて案内されることを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import InviteRemoteSetup from '@/components/server/overview/InviteRemoteSetup'
import type { MinecraftServer } from '@/types'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (key: string, params?: Record<string, unknown>) => (params ? `${key} ${JSON.stringify(params)}` : key) }),
}))

const server = { id: 's1', port: 25570, server_type: 'paper', status: 'running' } as MinecraftServer
let host: HTMLDivElement
let root: Root

const invite = (over: object = {}) =>
  ({ canOpenPort: true, unreachable: false, lanIp: '192.168.1.20', externalHost: '203.0.113.7', routerAddress: '203.0.113.7', publicAddress: null, findingAddress: false, diagnosing: false, findAddress: vi.fn(), openPort: vi.fn(async () => null), ...over }) as never
const render = (over?: object, bedrock = false) =>
  act(async () => root.render(<InviteRemoteSetup server={server} bedrock={bedrock} invite={invite(over)} />))
const button = (text: string) => Array.from(document.querySelectorAll('button')).find((el) => el.textContent?.trim() === text)
const click = (text: string) => act(async () => button(text)!.click())
const guide = () => button('invite.forward_manual')!.closest('section')!.querySelector('[id]')!

beforeEach(() => {
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})

it('says that an already forwarded port works, and lists what to enter and what to share', async () => {
  await render()
  expect(host.textContent).toContain('invite.forward_done')
  expect(guide().hasAttribute('hidden')).toBe(true)
  await click('invite.forward_manual')
  expect(guide().hasAttribute('hidden')).toBe(false)
  for (const text of ['192.168.1.20', '25570', 'invite.guide_port_tcp', '203.0.•••.•••:25570']) expect(guide().textContent).toContain(text)
})

it('names UDP for Bedrock and explains how to find an unknown home address', async () => {
  await render({ externalHost: '', routerAddress: '', lanIp: '' }, true)
  expect(guide().textContent).toContain('invite.guide_port_udp')
  expect(guide().textContent).toContain('invite.guide_lan_ip_unknown')
  expect(guide().textContent).toContain('invite.guide_external_unknown {"port":25570}')
})

it('puts the tunnel first and drops the automatic way when the home cannot be reached directly', async () => {
  await render({ unreachable: true, externalHost: '', routerAddress: '' })
  expect(Array.from(host.querySelectorAll('h3')).map((el) => el.textContent?.trim())).toEqual(['invite.tunnel_title', 'invite.forward_title'])
  expect(button('invite.router_action')).toBeUndefined()
  expect(button('invite.forward_manual')).toBeDefined()
})

it('uses the same button style before and after the confirmation, and shows the steps when the router refuses', async () => {
  const openPort = vi.fn(async () => 'no gateway')
  await render({ openPort })
  const before = button('invite.router_action')!
  await act(async () => before.click())
  const confirm = Array.from(document.querySelectorAll('button')).filter((el) => el.textContent === 'invite.router_action').find((el) => el !== before)!
  expect(before.classList.contains('btn-puffy')).toBe(true)
  expect(confirm.classList.contains('btn-puffy')).toBe(true)
  expect(confirm.className).not.toContain('btn-puffy-')
  await act(async () => confirm.click())
  expect(openPort).toHaveBeenCalledOnce()
  expect(host.querySelector('[role="alert"]')?.textContent).toContain('no gateway')
  expect(guide().hasAttribute('hidden')).toBe(false)
})

it('asks an outside service only when the guide is opened and the router does not know the address', async () => {
  const findAddress = vi.fn()
  await render({ externalHost: '', routerAddress: '', findAddress })
  expect(findAddress).not.toHaveBeenCalled()
  await click('invite.forward_manual')
  expect(findAddress).toHaveBeenCalledOnce()

  const known = vi.fn()
  await render({ findAddress: known })
  expect(known).not.toHaveBeenCalled()
  await render({ unreachable: true, externalHost: '', routerAddress: '', findAddress: known })
  expect(known).not.toHaveBeenCalled()
  expect(guide().textContent).toContain('invite.guide_unreachable')
})

it('covers the found address until it is asked for, and names the service', async () => {
  const publicAddress = { status: 'found', address: '198.51.100.9', provider: 'api.ipify.org', checked_at: null }
  await render({ externalHost: '198.51.100.9', routerAddress: '', publicAddress })
  await click('invite.forward_manual')
  expect(host.innerHTML).not.toContain('198.51.100.9')
  expect(guide().textContent).toContain('api.ipify.org')
  await click('ui.show_address')
  expect(guide().textContent).toContain('198.51.100.9:25570')
  await click('ui.hide_address')
  expect(host.innerHTML).not.toContain('198.51.100.9')
})

it('warns when the outside sees another address, and says so when the lookup is off or fails', async () => {
  await render({ publicAddress: { status: 'found', address: '198.51.100.9', provider: 'x', checked_at: null } })
  await click('invite.forward_manual')
  expect(guide().querySelector('[role="alert"]')?.textContent).toBe('invite.ip_mismatch')
  await render({ externalHost: '', routerAddress: '', publicAddress: { status: 'disabled', address: '', provider: '', checked_at: null } })
  expect(guide().textContent).toContain('invite.ip_disabled')
  expect(button('invite.ip_recheck')).toBeUndefined()
  await render({ externalHost: '', routerAddress: '', publicAddress: { status: 'failed', address: '', provider: '', checked_at: null } })
  expect(guide().textContent).toContain('invite.guide_external_unknown')
  expect(button('invite.ip_recheck')).toBeDefined()
})

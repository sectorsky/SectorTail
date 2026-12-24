// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests how server groups are laid out, edited, and moved, including servers the user may not change.
 * JA: サーバーグループの並び、編集、移動を、変更する権限のないサーバーがある場合も含めて検証する。
 */
import { act, useEffect } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const api = vi.hoisted(() => ({ create: vi.fn(), update: vi.fn(), operate: vi.fn(), reorder: vi.fn() }))
const locked = vi.hoisted(() => new Set<string>())
const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('react-hot-toast', () => ({ default: toast }))
vi.mock('@/contexts/I18nContext', () => ({
  useI18n: () => ({ t: (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key) }),
}))
vi.mock('@/contexts/AuthContext', () => ({ useAuth: () => ({ hasServerPermission: (_: string, id: string) => !locked.has(id) }) }))
vi.mock('@/hooks/useUiPreferences', () => ({ useUiPreferences: () => ({ preferences: {}, update: vi.fn() }) }))
vi.mock('@/lib/api/serverGroups', () => ({ serverGroupApi: api }))
vi.mock('@/lib/api', () => ({ default: {}, serverApi: { reorder: api.reorder } }))

import ServerGroupPower from '@/components/server/groups/ServerGroupPower'
import ServerGroupSection from '@/components/server/groups/ServerGroupSection'
import ServerGroupDialog from '@/components/server/groups/ServerGroupDialog'
import { useServerOrder } from '@/hooks/useServerOrder'
import type { ServerGroup, ServerGroupRun } from '@/lib/api/serverGroups'
import { suggestStartOrder, toServerUnits } from '@/lib/serverGroups'
import type { MinecraftServer } from '@/types'

const server = (id: string, server_type: string, group?: [string, number]) => ({
  id, name: id, display_name: id.toUpperCase(), server_type, status: 'stopped',
  group_id: group?.[0] ?? null, group_name: group ? `Group ${group[0]}` : '', group_position: group?.[1] ?? 0,
}) as unknown as MinecraftServer

const GROUP: ServerGroup = { id: 'g', name: 'Net', revision: 4, ready_timeout_seconds: 600, server_ids: ['a', 'b'], has_hidden_servers: false, can_edit: true, run: null, automations: { total: 0, enabled: 0, can_edit: true } }

describe('order of servers and groups', () => {
  it('puts a group where its first server is, in starting order', () => {
    const units = toServerUnits([server('x', 'paper'), server('b', 'paper', ['g', 1]), server('y', 'paper'), server('a', 'paper', ['g', 0])])
    expect(units.map((unit) => [unit.key, unit.servers.map((item) => item.id)])).toEqual([['x', ['x']], ['group:g', ['a', 'b']], ['y', ['y']]])
  })
  it('suggests game servers, then proxies, then companions', () => {
    const order = suggestStartOrder([server('m', 'mc_xbox_broadcast'), server('v', 'velocity'), server('p', 'paper'), server('f', 'fabric')])
    expect(order.map((item) => item.id)).toEqual(['p', 'f', 'v', 'm'])
  })
})

let host: HTMLDivElement
let root: Root
beforeEach(() => {
  vi.clearAllMocks()
  locked.clear()
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})

describe('ServerGroupDialog', () => {
  const onSaved = vi.fn()
  const onClose = vi.fn()
  const open = (servers: MinecraftServer[], group: ServerGroup | null = null) =>
    act(async () => root.render(<ServerGroupDialog group={group} servers={servers} onClose={onClose} onSaved={onSaved} />))
  const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => (el.getAttribute('aria-label') ?? el.textContent ?? '').trim() === name)!
  const click = (name: string) => act(async () => button(name).click())
  const type = (value: string) => act(async () => {
    const input = document.querySelector<HTMLInputElement>('input[maxlength="64"]')!
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
  })

  it('creates a group in the suggested order until the user arranges it', async () => {
    api.create.mockResolvedValue({ data: GROUP })
    await open([server('v', 'velocity'), server('p', 'paper'), server('q', 'paper')])
    expect(button('common.save').disabled).toBe(true)
    await type(' Net ')
    for (const id of ['V', 'P']) await click(`server_groups.add_server ${id}`)
    await click('overview.move_down P')
    await click('server_groups.add_server Q')
    await click('common.save')
    expect(api.create).toHaveBeenCalledWith({ name: 'Net', server_ids: ['v', 'p', 'q'], ready_timeout_seconds: 600 })
    expect(onSaved).toHaveBeenCalled()
  })
  it('sends the revision it was opened with and stays open when someone else was faster', async () => {
    api.update.mockRejectedValue({ response: { status: 409, data: { detail: 'i18n:api.server_groups.changed_elsewhere' } } })
    await open([server('a', 'paper', ['g', 0]), server('b', 'paper', ['g', 1])], GROUP)
    await click('server_groups.remove_server A')
    await click('common.save')
    expect(api.update).toHaveBeenCalledWith('g', { name: 'Net', server_ids: ['b'], ready_timeout_seconds: 600, revision: 4 })
    expect(toast.error).toHaveBeenCalled()
    expect(onClose).not.toHaveBeenCalled()
  })
  it('does not offer a server whose current group has a server the user may not change', async () => {
    locked.add('z')
    await open([server('p', 'paper'), server('y', 'paper', ['h', 0]), server('z', 'paper', ['h', 1])])
    expect(button('server_groups.add_server P').disabled).toBe(false)
    expect(button('server_groups.add_server Y').disabled).toBe(true)
    expect(button('server_groups.add_server Z').disabled).toBe(true)
  })
})

describe('controls of a group', () => {
  const onChanged = vi.fn()
  const text = () => document.body.textContent ?? ''
  const button = (name: string) => Array.from(document.querySelectorAll('button')).find((el) => (el.getAttribute('aria-label') ?? el.textContent ?? '').trim() === name)
  const click = (name: string) => act(async () => button(name)!.click())
  const member = (id: string, status: string, online_players = 0) => ({ ...server(id, 'paper', ['g', 0]), status, online_players }) as MinecraftServer
  const power = (servers: MinecraftServer[], group: Partial<ServerGroup> = {}) =>
    act(async () => root.render(<ServerGroupPower group={{ ...GROUP, ...group }} servers={servers} extraItems={[]} onChanged={onChanged} />))
  const run = (over: Partial<ServerGroupRun>): ServerGroupRun => ({ id: 'r1', action: 'start', status: 'running', cancelling: false, can_resume: false, can_cancel: true, servers: [], ...over })
  const progress = (over: Partial<ServerGroupRun>) =>
    act(async () => root.render(
      <ServerGroupSection name="Net" group={{ ...GROUP, run: run(over) }} servers={[member('a', 'running'), member('b', 'stopped')]} onChanged={onChanged} onEdit={vi.fn()} onUngroup={vi.fn()}>
        <i />
      </ServerGroupSection>,
    ))
  beforeEach(() => {
    window.localStorage.clear()
    api.operate.mockResolvedValue({ data: GROUP })
  })

  it('starts without asking, but stops only after showing how many people are playing', async () => {
    await power([member('a', 'running', 2), member('b', 'stopped')])
    await click('server_groups.start_rest')
    expect(api.operate).toHaveBeenLastCalledWith('g', 'start')
    await power([member('a', 'running', 2), member('b', 'running', 1)])
    await click('server_groups.stop_all')
    expect(api.operate).toHaveBeenCalledTimes(1)
    expect(text()).toContain('server_groups.confirm_players 3')
    await click('server.action.stop')
    expect(api.operate).toHaveBeenLastCalledWith('g', 'stop')
  })
  it('names the servers that will be left out', async () => {
    locked.add('b')
    await power([member('a', 'stopped'), member('b', 'stopped')])
    await click('server_groups.start_all')
    expect(api.operate).not.toHaveBeenCalled()
    expect(text()).toContain('server_groups.confirm_excluded B')
  })
  it('offers no second operation while one is running', async () => {
    await power([member('a', 'running'), member('b', 'stopped')], { run: run({}) })
    expect(button('server_groups.start_rest')).toBeUndefined()
  })
  it('can be cancelled while running and continued after a failure', async () => {
    await progress({ servers: [{ id: 'a', state: 'preparing', reason: '' }, { id: 'b', state: 'pending', reason: '' }] })
    await click('server_groups.cancel')
    expect(api.operate).toHaveBeenLastCalledWith('g', 'cancel')
    await progress({ status: 'failed', can_resume: true, servers: [{ id: 'a', state: 'done', reason: '' }, { id: 'b', state: 'failed', reason: 'port_in_use' }] })
    expect(text()).toContain('server_groups.start_failed')
    expect(button('server_groups.start_rest')).toBeUndefined()
    await click('server_groups.resume')
    expect(api.operate).toHaveBeenLastCalledWith('g', 'resume')
  })
  it('disappears after success and once a result has been closed, until the next operation', async () => {
    await progress({ status: 'success' })
    expect(host.querySelector('[role=status]')).toBeNull()
    await progress({ status: 'cancelled' })
    await click('common.close')
    expect(host.querySelector('[role=status]')).toBeNull()
    expect(button('server_groups.start_rest')).toBeDefined()
    await progress({ id: 'r2', status: 'cancelled' })
    expect(host.textContent).toContain('server_groups.was_cancelled')
  })
})

describe('useServerOrder with groups', () => {
  let order: ReturnType<typeof useServerOrder>
  function Probe({ servers, report }: { servers: MinecraftServer[]; report: (value: ReturnType<typeof useServerOrder>) => void }) {
    const value = useServerOrder({ servers, hasServerPermission: (_, id) => !locked.has(id), onSaved: () => {}, t: (key) => key })
    useEffect(() => report(value))
    return null
  }
  const start = async (servers: MinecraftServer[]) => {
    await act(async () => root.render(<Probe servers={servers} report={(value) => { order = value }} />))
    await act(async () => order.startReorder())
  }
  const SERVERS = [server('a', 'paper', ['g', 0]), server('b', 'paper', ['g', 1]), server('x', 'paper'), server('y', 'paper')]

  it('moves all servers of a group together', async () => {
    api.reorder.mockResolvedValue({ data: SERVERS })
    await start(SERVERS)
    await act(async () => order.moveNext('group:g'))
    await act(async () => order.saveOrder())
    expect(api.reorder).toHaveBeenCalledWith(['x', 'a', 'b', 'y'])
  })
  it('keeps a group in place when one of its servers may not be changed', async () => {
    locked.add('b')
    api.reorder.mockResolvedValue({ data: SERVERS })
    await start(SERVERS)
    expect(order.getItemState('group:g').canEdit).toBe(false)
    await act(async () => order.movePrev('y'))
    expect(order.displayUnits.map((unit) => unit.key)).toEqual(['group:g', 'y', 'x'])
    await act(async () => order.saveOrder())
    expect(api.reorder).toHaveBeenCalledWith(['y', 'x'])
  })
})

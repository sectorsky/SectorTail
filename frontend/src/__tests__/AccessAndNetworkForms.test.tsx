// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests what the permission form sends, and the wording and defaults that depend on the environment.
 * JA: 個別の権限のフォームが渡す内容と、環境によって変わる案内や初期値を検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { slugFromName } from '@/components/security/ssoPresets'
import { judgePortForwarding } from '@/components/network/GatewayDiagnosticsCard'
import GrantForm from '@/components/rbac/GrantForm'
import { roleDescription } from '@/components/rbac/roleDescription'
import type { GatewayDiagnostics } from '@/lib/api/network'
import type { Permission } from '@/types'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: (key: string) => key }) }))

let host: HTMLDivElement
let root: Root
beforeEach(() => {
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})

const button = (text: string) => Array.from(document.querySelectorAll('button')).find((el) => el.textContent?.includes(text))!
const click = (text: string) => act(async () => button(text).click())
const choose = (select: HTMLSelectElement, value: string) =>
  act(async () => {
    select.value = value
    select.dispatchEvent(new Event('change', { bubbles: true }))
  })

describe('GrantForm', () => {
  const permissions = [
    { key: 'server.console.read', description: 'console' },
    { key: 'menu.metrics.read', description: 'metrics' },
  ] as Permission[]

  it('limits a server permission to the chosen server, and drops the server for one that covers the whole app', async () => {
    const onAdd = vi.fn()
    await act(async () => root.render(<GrantForm permissions={permissions} servers={[{ id: 's1', name: 'one' }]} onAdd={onAdd} onCancel={() => {}} />))
    expect(button('grants.add').disabled).toBe(true)
    await click('grants.choose')
    await click('console')
    const server = host.querySelector('select')!
    await choose(server, 's1')
    await click('grants.deny')
    await click('grants.add')
    expect(onAdd).toHaveBeenLastCalledWith({ permission_key: 'server.console.read', effect: 'deny', server_id: 's1', expires_at: null, reason: '' })

    await click('console')
    await click('metrics')
    expect(server.disabled).toBe(true)
    await click('grants.add')
    expect(onAdd).toHaveBeenLastCalledWith(expect.objectContaining({ permission_key: 'menu.metrics.read', server_id: null }))
  })
})

it('recommends port forwarding only where it can work', () => {
  const judge = (over: Partial<GatewayDiagnostics>) => judgePortForwarding({ upnp_available: false, natpmp_available: false, cgnat_suspected: false, docker_bridge_suspected: false, ...over } as GatewayDiagnostics)
  expect(judge({ natpmp_available: true })).toBe('automatic')
  expect(judge({ upnp_available: true, cgnat_suspected: true })).toBe('unreachable')
  expect(judge({ docker_bridge_suspected: true })).toBe('docker')
  expect(judge({})).toBe('manual')
})

it('translates the built-in role text until somebody rewrites it', () => {
  const stored = '一般ユーザー用のシステムロール (削除不可)'
  const t = (key: string) => key
  expect(roleDescription({ name: 'user', description: stored, is_system_role: true }, t)).toBe('roles.built_in_user')
  expect(roleDescription({ name: 'user', description: '友達用', is_system_role: true }, t)).toBe('友達用')
  expect(roleDescription({ name: 'user', description: stored, is_system_role: false }, t)).toBe(stored)
})

it('makes a sign-in service ID the API accepts from any name', () => {
  expect(slugFromName('My Company, Inc.')).toBe('my-company-inc')
  expect(slugFromName('会社')).toBe('sso')
  expect(slugFromName('a'.repeat(80))).toHaveLength(64)
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests for the logic behind creating, importing, inviting, and looking after a first server.
 * JA: 最初のサーバーの作成・取り込み・友達の招待・自動の世話を支える処理のテスト。
 */
import { describe, expect, it, vi } from 'vitest'

const { calls, profiles } = vi.hoisted(() => ({ calls: [] as Array<[string, ...unknown[]]>, profiles: [] as unknown[] }))
vi.mock('@/lib/api', () => ({
  default: {},
  serverApi: {},
  backupApi: {
    listProfiles: async () => ({ data: profiles }),
    createProfile: async (...args: unknown[]) => { calls.push(['profile', ...args]); return { data: { id: 'new-profile' } } },
  },
  automationApi: { create: async (...args: unknown[]) => { calls.push(['automation', ...args]) } },
}))

import { toSessionPatch } from '@/components/import/ImportUploadTab'
import { stepId } from '@/components/dashboard/widgets/NextStepsWidget'
import { CREATE_SERVER_PRESETS, fitPresetMemory } from '@/components/server/createServerPresets'
import { awaySince } from '@/hooks/useAwaySince'
import { remoteAddresses } from '@/hooks/useInvite'
import type { ServerNetworkStatus } from '@/lib/api/network'
import type { Automation } from '@/lib/automation'
import { buildAutoBackupPayload, findAutoBackups, setUpAutoBackup, supportsAfterPlayBackup } from '@/lib/autoBackup'
import { serverLoadLevel } from '@/lib/serverLoad'

const t = (key: string) => key

describe('automatic backup', () => {
  it('saves after playing: five empty minutes or one stopped minute, once ten minutes were played', () => {
    const payload = buildAutoBackupPayload('srv', 'profile', 'after_play', t)
    expect(payload.trigger).toMatchObject({
      type: 'event',
      events: [
        { kind: 'state.changed', condition: { op: 'and', children: [{ category: 'player', kind: 'count', operator: 'eq', value: 0, duration_seconds: 300 }] } },
        { kind: 'state.changed', condition: { op: 'and', children: [{ category: 'server_state', kind: 'status', operator: 'one_of', value: 'stopped,crashed', debounce_seconds: 60 }] } },
      ],
    })
    expect(payload.conditions.children).toMatchObject([{ category: 'player', kind: 'played_minutes', operator: 'ge', value: 10 }])
    expect(payload.tasks).toMatchObject([{ task_type: 'backup_run_profile', params: { profile_id: 'profile' } }])
    expect(payload.is_enabled).toBe(true)
  })

  it('saves every night at four', () => {
    expect(buildAutoBackupPayload('srv', 'profile', 'nightly', t).trigger).toMatchObject({ type: 'schedule', kind: 'cron', cron: '0 4 * * *' })
  })

  it('creates backup settings keeping seven copies, or reuses the existing ones', async () => {
    await setUpAutoBackup('srv', 'nightly', t)
    expect(calls[0]).toEqual(['profile', 'srv', { name: 'care.backup_profile_name', max_keep_count: 7 }])
    expect(calls[1][1]).toMatchObject({ tasks: [{ params: { profile_id: 'new-profile' } }] })
    calls.length = 0
    profiles.push({ id: 'existing' })
    await setUpAutoBackup('srv', 'after_play', t)
    expect(calls).toHaveLength(1)
    expect(calls[0][1]).toMatchObject({ tasks: [{ params: { profile_id: 'existing' } }] })
  })

  it('recognizes backups set up on any screen', () => {
    const automation = (patch: object) => ({ id: 'a', is_enabled: true, server_id: 'srv', tasks: [{ task_type: 'backup_run_profile' }], ...patch }) as unknown as Automation
    const found = (patch: object) => findAutoBackups([automation(patch)], 'srv').length
    expect(found({})).toBe(1)
    expect(found({ server_id: null, tasks: [{ task_type: 'backup_run_profile', params: { server_id: 'srv' } }] })).toBe(1)
    expect(found({ server_id: 'other' })).toBe(0)
    expect(found({ is_enabled: false })).toBe(0)
    expect(found({ tasks: [{ task_type: 'backup_run_profile', enabled: false }] })).toBe(0)
    expect(found({ tasks: [{ task_type: 'server_restart' }] })).toBe(0)
  })

  it('does not offer the after-play schedule to proxies', () => {
    expect(supportsAfterPlayBackup('paper')).toBe(true)
    expect(supportsAfterPlayBackup('velocity')).toBe(false)
  })
})

it('fits the suggested memory to the machine', () => {
  const [friends] = CREATE_SERVER_PRESETS
  expect(fitPresetMemory(friends, null).max_memory).toBe('4G')
  expect(fitPresetMemory(friends, 16384).max_memory).toBe('4G')
  expect(fitPresetMemory(friends, 4096)).toEqual({ min_memory: '1G', max_memory: '2G' })
  expect(fitPresetMemory(friends, 1024).max_memory).toBe('2G')
})

it('sends edited import settings under the names the import session uses', () => {
  expect(toSessionPatch({ name: 'world', port: '25570', port_secondary: '' }, false)).toEqual({ target_server_name: 'world', assigned_port: 25570, port_secondary: undefined })
  expect(toSessionPatch({ mc_version: '1.21', java_version: '21' }, false)).toEqual({ mc_version: '1.21', java_version: '21' })
  expect(toSessionPatch({ server_type: 'bedrock', mc_version: '', java_version: '25' }, true)).toEqual({ server_type: 'bedrock', mc_version: '', java_version: '' })
})

describe('invite addresses', () => {
  const mapping = (patch: object) => ({ id: 'm', protocol: 'TCP', internal_port: 25565, external_port: 25565, external_ip: '203.0.113.5', status: 'active', ...patch })
  const status = (mappings: object[], tunnels: object[] = []) => ({ server_id: 'srv', upnp_enabled: true, mappings, tunnels }) as unknown as ServerNetworkStatus

  it('offers only addresses that friends can reach', () => {
    expect(remoteAddresses(null, 25565)).toEqual([])
    expect(remoteAddresses(status([mapping({}), mapping({ id: 'u', protocol: 'UDP' })]), 25565)).toMatchObject([{ host: '203.0.113.5', port: 25565, kind: 'router' }])
    for (const external_ip of ['192.168.1.4', '10.0.0.2', '172.20.0.9', '100.64.3.3', '']) {
      expect(remoteAddresses(status([mapping({ external_ip })]), 25565)).toEqual([])
    }
    expect(remoteAddresses(status([mapping({ status: 'failed' })]), 25565)).toEqual([])
    expect(remoteAddresses(status([mapping({ internal_port: 19133 })]), 25565)).toEqual([])
  })

  it('prefers tunnels, which keep the home address private', () => {
    const tunnel = (public_address: string, state = 'running') => ({ id: public_address, status: state, public_address })
    expect(remoteAddresses(status([mapping({})], [tunnel('tcp://play.example.net:41234')]), 25565)).toMatchObject([
      { host: 'play.example.net', port: 41234, kind: 'tunnel' },
      { kind: 'router' },
    ])
    expect(remoteAddresses(status([], [tunnel('friends.example.net')]), 25565)).toMatchObject([{ host: 'friends.example.net', port: null }])
    expect(remoteAddresses(status([], [tunnel('play.example.net', 'stopped')]), 25565)).toEqual([])
  })
})

it('describes the server load in three plain levels', () => {
  expect(serverLoadLevel(null, undefined)).toBeNull()
  expect(serverLoadLevel(20, 12)).toBe('good')
  expect(serverLoadLevel(20, 61)).toBe('busy')
  expect(serverLoadLevel(16.5, null)).toBe('busy')
  expect(serverLoadLevel(9, 110)).toBe('heavy')
})

it('reports at least half a day on the home screen', () => {
  const now = Date.parse('2026-03-10T09:00:00Z')
  expect(awaySince(null, now)).toBe('2026-03-09T09:00:00.000Z')
  expect(awaySince('2026-03-10T08:59:00Z', now)).toBe('2026-03-09T21:00:00.000Z')
  expect(awaySince('2026-03-07T12:00:00+00:00', now)).toBe('2026-03-07T12:00:00.000Z')
  expect(awaySince('broken', now)).toBe('2026-03-09T21:00:00.000Z')
})

it('identifies dismissed suggestions in the form the account settings accept', () => {
  const uuid = '5a5f8133-0671-40aa-9e0e-d9a368c1d67f'
  expect(stepId({ kind: 'auto_backup', server_id: uuid, server_name: '' })).toBe(`next.auto_backup.${uuid}`)
  expect(stepId({ kind: 'invite_friends', server_id: uuid, server_name: '' })).toBe('next.invite_friends')
  expect(stepId({ kind: 'auto_backup', server_id: uuid, server_name: '' })).toMatch(/^[a-z0-9_.:-]{1,80}$/)
})

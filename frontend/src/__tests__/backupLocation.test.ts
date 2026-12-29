// @vitest-environment node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Verifies which combinations of save locations are accepted and how the offered fixes repair the others.
 * JA: 保存する場所の組み合わせのうち、どれを認めるかと、示した直し方で問題が解消することを検証する。
 */
import { describe, expect, it } from 'vitest'
import { directPlacesFirst, enabledPlaces, locationOf, locationProblems, placesFor, placesToSave, relaySourceId, type LocationSettings } from '@/lib/backupLocation'
import type { BackupProfile, BackupStorageTarget } from '@/types'

const place = (id: string, storage_type: string, priority: number, is_enabled = true) => ({ id, name: id, storage_type, priority, is_enabled }) as BackupStorageTarget
const DIRECT = new Set(['smb', 'sftp', 's3'])
const settings = (values: Partial<LocationSettings>): LocationSettings => ({ location: 'external', writeMode: 'direct', format: 'zip', targets: [place('nas', 'smb', 1)], directTypes: DIRECT, ...values })

describe('backup location', () => {
  it('reads existing settings as before', () => {
    const profile = { storage_targets: '[]' } as BackupProfile
    expect(locationOf(profile, [])).toBe('local')
    expect(locationOf(profile, [place('nas', 'smb', 1)])).toBe('both')
    expect(locationOf(profile, [place('nas', 'smb', 1, false)])).toBe('local')
    expect(locationOf({ ...profile, keep_local: false }, [])).toBe('external')
  })

  it('never accepts settings that save nowhere', () => {
    expect(locationProblems(settings({ targets: [] }))).toEqual(['no_place'])
    expect(locationProblems(settings({ targets: [place('nas', 'smb', 1, false)], writeMode: 'staged' }))).toEqual(['no_place'])
    expect(locationProblems(settings({ location: 'local', targets: [] }))).toEqual([])
  })

  it('names every obstacle to direct writing', () => {
    expect(locationProblems(settings({}))).toEqual([])
    expect(locationProblems(settings({ format: '7z' }))).toEqual(['format'])
    expect(locationProblems(settings({ format: '7z', writeMode: 'staged' }))).toEqual([])
    expect(locationProblems(settings({ targets: [place('od', 'onedrive', 1)] }))).toEqual(['no_direct_place'])
    expect(locationProblems(settings({ targets: [place('od', 'onedrive', 1), place('nas', 'smb', 2)] }))).toEqual(['order'])
    expect(locationProblems(settings({ targets: [place('od', 'onedrive', 1, false), place('nas', 'smb', 2)] }))).toEqual([])
    expect(locationProblems(settings({ targets: [place('od', 'onedrive', 1)], directTypes: null }))).toEqual([])
  })

  it('repairs the order without shuffling the rest', () => {
    const targets = [place('od', 'onedrive', 1), place('b', 'sftp', 2), place('a', 'smb', 3)]
    const fixed = directPlacesFirst(targets, DIRECT)
    expect(fixed.map((target) => [target.id, target.priority])).toEqual([['b', 1], ['a', 2], ['od', 3]])
    expect(locationProblems(settings({ targets: fixed }))).toEqual([])
  })

  it('marks the relay source only when there is something to relay', () => {
    const targets = [place('od', 'onedrive', 1), place('nas', 'smb', 2)]
    expect(relaySourceId(settings({ targets }))).toBe('nas')
    expect(relaySourceId(settings({}))).toBeNull()
    expect(relaySourceId(settings({ targets, writeMode: 'staged' }))).toBeNull()
  })

  it('keeps registered places when only local is chosen', () => {
    const saved = placesToSave('local', [place('nas', 'smb', 1)])
    expect(saved).toMatchObject([{ id: 'nas', is_enabled: false }])
    expect(enabledPlaces(placesFor('both', saved)).map((target) => target.id)).toEqual(['nas'])
    expect(placesFor('both', [place('a', 'smb', 1), place('b', 'smb', 2, false)]).map((target) => target.is_enabled)).toEqual([true, false])
  })
})

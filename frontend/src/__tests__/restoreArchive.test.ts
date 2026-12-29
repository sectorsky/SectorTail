// @vitest-environment node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Verifies which paths a partial restore sends and which backup destinations can be used.
 * JA: 一部だけを元に戻すときに送るパスと、使える保存先の判定を検証する。
 */
import { describe, expect, it } from 'vitest'
import { placeName, previewErrorKey, sourceLabel, sourcePayload, sourcesOf, sourceState } from '@/lib/restoreSource'
import { buildTree, filterTree, folderPathsOf, nodeState, targetPathsOf } from '@/lib/restoreTree'
import type { Backup, RestoreSource } from '@/types'

const file = (name: string) => ({ name, size: 1, is_dir: false })
const TREE = buildTree([file('world/region/r.0.0.mca'), file('world/level.dat'), file('server.properties'), { name: 'empty/', size: 0, is_dir: true }])

describe('restore tree', () => {
  it('lists folders first and knows every file below them', () => {
    expect(TREE.children.map((node) => node.name)).toEqual(['empty', 'world', 'server.properties'])
    expect(TREE.leafPaths).toEqual(['empty', 'world/region/r.0.0.mca', 'world/level.dat', 'server.properties'])
    expect(folderPathsOf(TREE)).toEqual(['empty', 'world', 'world/region'])
  })

  it('sends an empty list for the whole archive and the smallest list otherwise', () => {
    expect(targetPathsOf(TREE, new Set())).toEqual([])
    expect(targetPathsOf(TREE, new Set(TREE.leafPaths))).toEqual([])
    expect(targetPathsOf(TREE, new Set(['world/region/r.0.0.mca', 'world/level.dat']))).toEqual(['world'])
    expect(targetPathsOf(TREE, new Set(['world/level.dat', 'server.properties']))).toEqual(['world/level.dat', 'server.properties'])
  })

  it('marks a folder as partly chosen and keeps parents while searching', () => {
    const world = TREE.children[1]
    expect(nodeState(world, new Set(['world/level.dat']))).toBe('partial')
    expect(filterTree(TREE, 'LEVEL')?.leafPaths).toEqual(['world/level.dat'])
    expect(filterTree(TREE, 'missing')).toBeNull()
  })
})

describe('restore sources', () => {
  const remote = (values: Partial<RestoreSource>): RestoreSource => ({ kind: 'destination', storage_type: 's3', destination_id: 'd1', remote_path: 'b.zip', ...values })

  it('treats a backup without recorded places as stored locally', () => {
    expect(sourcesOf({ path: '/b.zip', name: 'b', size_bytes: 3 } as Backup)).toMatchObject([{ kind: 'local', remote_path: '/b.zip', available: true }])
  })

  it('blocks only places that are confirmed to be unusable', () => {
    expect(sourceState(remote({ available: false, unavailable_reason: 'missing' }), false)).toMatchObject({ blocked: true, labelKey: 'backup.source_missing' })
    expect(sourceState(remote({ available: null, unavailable_reason: 'unauthorized' }), false).blocked).toBe(true)
    expect(sourceState(remote({ available: null, unavailable_reason: 'network_error' }), false)).toMatchObject({ selectable: true, blocked: false })
    expect(sourceState(remote({ available: null }), true).selectable).toBe(false)
  })

  it('sends only the path for local files and the destination for other places', () => {
    expect(sourcePayload({ kind: 'local', storage_type: 'local', destination_id: 'x', remote_path: '/b.zip' })).toEqual({ kind: 'local', remote_path: '/b.zip' })
    expect(sourcePayload(remote({ remote_file_id: 'f1' }))).toEqual({ kind: 'destination', destination_id: 'd1', remote_path: 'b.zip', remote_filename: undefined, remote_file_id: 'f1' })
  })

  it('blocks a place whose connection was deleted', () => {
    expect(sourceState(remote({ available: false, unavailable_reason: 'disconnected' }), false)).toMatchObject({ blocked: true, labelKey: 'backup.source_disconnected' })
  })

  it('names places the way the user did', () => {
    const t = (key: string) => key
    expect(placeName(remote({ destination_name: 'NAS' }), t)).toBe('NAS')
    expect(placeName(remote({ kind: 'local', storage_type: 'local' }), t)).toBe('backup.source_label_local')
    expect(sourceLabel(remote({ storage_type: 'local' }), t)).toBe('backup.source_label_folder')
    expect(sourceLabel(remote({ storage_type: 'webdav' }), t)).toBe('backup.source_label_webdav')
  })

  it('explains why an archive could not be read', () => {
    expect(previewErrorKey({ response: { status: 400, data: { detail: 'i18n:backup.notif.decryption_failed?x=1' } } })).toBe('backup.notif.decryption_failed')
    expect(previewErrorKey({ response: { status: 404 } })).toBe('backup.preview_source_missing')
    expect(previewErrorKey(new Error('offline'))).toBe('backup.preview_source_error')
  })
})

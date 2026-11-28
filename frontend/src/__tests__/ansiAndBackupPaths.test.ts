// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests for ANSI console log parsing and backup target path classification utilities.
 * JA: ANSI コンソールログ解析ヘルパーおよびバックアップ対象パス正規化・分類ユーティリティの単体テスト。
 */
import { describe, expect, it } from 'vitest'
import {
  classifySelectedPaths,
  dedupeBackupPaths,
  hasGlobMagic,
  matchRootGlob,
  normalizeBackupPath,
  visibleBackupTreeItems,
} from '@/components/backup/backupPathUtils'
import { parseAnsiSegments, stripAnsi } from '@/lib/ansiParser'
import type { FileItem } from '@/types'

const makeItem = (name: string, is_dir: boolean, path = name): FileItem => ({
  name,
  path,
  is_dir,
  size: is_dir ? 0 : 128,
  modified: 0,
})

describe('ansiParser utilities', () => {
  it('strips SGR and CSI ANSI sequences cleanly', () => {
    expect(stripAnsi('\x1b[32m[INFO]\x1b[0m Server ready\x1b[1G')).toBe('[INFO] Server ready')
    expect(stripAnsi('')).toBe('')
  })

  it('splits styled ANSI segments including 256-color and 24-bit RGB sequences', () => {
    const segments = parseAnsiSegments(
      '\x1b[1;32mGreenBold\x1b[0m \x1b[38;5;196mIndexed\x1b[38;2;10;20;30mTrueColor\x1b[39mPlain',
    )
    expect(segments.map((s) => s.text).join('')).toBe('GreenBold IndexedTrueColorPlain')
    expect(segments[0].className).toContain('text-emerald-600')
    expect(segments[0].className).toContain('font-bold')
  })
})

describe('backupPathUtils helpers', () => {
  it('normalizes slashes and filters hidden session.lock entries', () => {
    expect(normalizeBackupPath(' ./world\\region/ ')).toBe('world/region')
    expect(normalizeBackupPath('.')).toBe('')
    expect(
      dedupeBackupPaths(['./world/', 'world', 'world/session.lock', 'session.lock', 'plugins']),
    ).toEqual(['world', 'plugins'])

    const visible = visibleBackupTreeItems([
      makeItem('world', true),
      makeItem('session.lock', false),
      makeItem('server.properties', false),
    ])
    expect(visible.map((i) => i.name)).toEqual(['world', 'server.properties'])
  })

  it('expands top-level globs excluding backups and classifies matched vs unmatched selections', () => {
    const roots: FileItem[] = [
      makeItem('world', true),
      makeItem('world_nether', true),
      makeItem('backups', true),
      makeItem('server.properties', false),
    ]
    expect(hasGlobMagic('world*')).toBe(true)
    expect(hasGlobMagic('world')).toBe(false)
    expect(matchRootGlob('*', roots)).toEqual(['world', 'world_nether', 'server.properties'])

    const loaded = new Map<string, FileItem[]>([
      ['world', [makeItem('level.dat', false, 'world/level.dat')]],
    ])
    const classified = classifySelectedPaths(
      ['world/level.dat', 'world/missing.dat', 'world_nether/DIM-1', 'logs/*.log', 'ghost'],
      roots,
      loaded,
      true,
    )
    expect(classified.matched).toEqual(['world/level.dat', 'world_nether/DIM-1'])
    expect(classified.unmatched).toEqual(['world/missing.dat', 'logs/*.log', 'ghost'])
  })
})

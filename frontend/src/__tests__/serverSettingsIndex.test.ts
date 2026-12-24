// @vitest-environment node
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Verifies the settings search: every entry has wording and an anchor, and results fit the server's edition.
 * JA: 設定検索の検証。すべての項目に文言と移動先があり、サーバーの種類に合う結果だけを返すことを確かめる。
 */
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { PROPERTY_PREFIX, searchSettings, SETTING_ENTRIES } from '@/lib/serverSettingsIndex'

function translator(lang: string) {
  const dictionary = JSON.parse(fs.readFileSync(path.join(process.cwd(), '..', 'data', 'lang', `${lang}.json`), 'utf8'))
  return (key: string) => {
    const text = key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], dictionary)
    return typeof text === 'string' ? text : key
  }
}

function sources(folder: string): string {
  return fs.readdirSync(folder, { withFileTypes: true, recursive: true })
    .filter((entry) => entry.isFile() && entry.name.endsWith('.tsx'))
    .map((entry) => fs.readFileSync(path.join(entry.parentPath, entry.name), 'utf8'))
    .join('\n')
}

describe('server settings search', () => {
  it('has wording in both languages for every entry', () => {
    for (const lang of ['ja_JP', 'en_US']) {
      const t = translator(lang)
      expect(SETTING_ENTRIES.filter((entry) => t(entry.labelKey) === entry.labelKey).map((entry) => entry.id)).toEqual([])
    }
  })

  it('leads every entry to a place on the page', () => {
    const code = sources(path.join(process.cwd(), 'src/components/server')) + sources(path.join(process.cwd(), 'src/app/servers'))
    const missing = SETTING_ENTRIES.filter((entry) => !entry.id.startsWith(PROPERTY_PREFIX) && !code.includes(`<Setting id="${entry.id}"`))
    expect(missing.map((entry) => entry.id)).toEqual([])
  })

  it('finds settings by label, technical name, and other words', () => {
    const t = translator('ja_JP')
    const ids = (query: string, type = 'paper') => searchSettings(query, type, t).map((entry) => entry.id)
    expect(ids('難易度')[0]).toBe('property:difficulty')
    expect(ids('Xmx')).toContain('memory')
    expect(ids('ＲＣＯＮ')).toEqual(['rcon'])
    expect(ids('')).toEqual([])
  })

  it('leaves out settings the server does not have', () => {
    const t = translator('en_US')
    expect(searchSettings('rcon', 'bedrock', t)).toEqual([])
    expect(searchSettings('memory', 'bedrock', t).map((entry) => entry.id)).not.toContain('memory')
    expect(searchSettings('difficulty', 'velocity', t)).toEqual([])
  })
})

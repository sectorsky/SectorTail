// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unit tests verifying Minecraft MOTD formatting encoding, decoding, parsing, and validation.
 * JA: Minecraft MOTD フォーマットのエンコード、デコード、§記法解析、およびバリデーション単体テスト。
 */
import { describe, expect, it } from 'vitest'
import {
  MOTD_COLOR_MAP,
  decodeMotdFromProperties,
  encodeMotdForProperties,
  insertCodeAt,
  insertNewlineAt,
  normalizeBedrockServerName,
  parseMotdToLines,
  requiresUnicodeEscape,
  validateBedrockServerName,
  validateJavaMotd,
} from '@/lib/motd'

describe('motd parser and encoder utilities', () => {
  it('encodes and decodes Java server.properties MOTD with Unicode escape handling', () => {
    expect(requiresUnicodeEscape('1.19.4')).toBe(true)
    expect(requiresUnicodeEscape('1.20.1')).toBe(false)

    const encodedLegacy = encodeMotdForProperties('§aようこそ\n§b2行目', 'paper', '1.19.4')
    expect(encodedLegacy).toContain('\\u00A7a')
    expect(encodedLegacy).toContain('\\n')
    expect(encodedLegacy).toContain('\\u3088')

    const decoded = decodeMotdFromProperties(encodedLegacy, 'paper')
    expect(decoded).toBe('§aようこそ\n§b2行目')
  })

  it('normalizes and validates Bedrock server-name strings', () => {
    expect(normalizeBedrockServerName('  My\nBedrock  ')).toBe('My Bedrock')
    expect(validateBedrockServerName('Vanilla Server')).toBeNull()
    expect(validateBedrockServerName('Bad;Server')).toBe('motd_editor.err_semicolon')
  })

  it('parses section-sign color and style codes per line and enforces two-line cap', () => {
    const lines = parseMotdToLines('§a§lHi§r!\nLine2')
    expect(lines).toHaveLength(2)
    expect(lines[0]).toHaveLength(3)
    expect(lines[0][0]).toMatchObject({ char: 'H', color: MOTD_COLOR_MAP.a, bold: true })
    expect(lines[0][2]).toMatchObject({ char: '!', color: MOTD_COLOR_MAP.f, bold: false })

    expect(validateJavaMotd('Line1\nLine2')).toEqual([])
    expect(validateJavaMotd('Line1\nLine2\nLine3')).toEqual(['motd_editor.err_too_many_lines'])

    expect(insertCodeAt('Hello', 'a', 0, 0)).toEqual({ text: '§aHello', caret: 2 })
    expect(insertNewlineAt('Line1', 5, 5)).toEqual({ text: 'Line1\n', caret: 6 })
    expect(insertNewlineAt('Line1\nLine2', 5, 5)).toBeNull()
  })
})

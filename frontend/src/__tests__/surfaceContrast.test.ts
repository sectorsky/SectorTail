// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that panels, grooves, and selected items stay distinguishable from what surrounds them in both themes.
 * JA: 囲み・溝・選択中の項目が、両テーマで周囲の面と見分けられることを検証する。
 */
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const css = readFileSync(resolve(__dirname, '../app/globals.css'), 'utf-8')
const block = (start: string) => css.slice(css.indexOf(start), css.indexOf('\n}', css.indexOf(start)))
const read = (source: string) => Object.fromEntries([...source.matchAll(/--color-([\w-]+):\s*(#[0-9a-f]{6})/gi)].map((match) => [match[1], match[2]]))

const cardFill = (start: string) => (/linear-gradient\(180deg, (#\w+) 0%, (#\w+) 100%\)/.exec(css.slice(css.indexOf(start))) ?? []).slice(1, 3)

const base = { ...read(block('@theme {')), ...read(block(':root {')) }
const themes = {
  light: { ...base, cards: cardFill('\n  .card-puffy {') },
  dark: { ...base, ...read(block('.dark {')), cards: cardFill('\n  .dark .card-puffy {') },
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
function contrast(a: string, b: string): number {
  const [low, high] = [luminance(a), luminance(b)].sort((x, y) => x - y)
  return (high + 0.05) / (low + 0.05)
}

describe.each(Object.entries(themes))('%s theme', (_name, theme) => {
  const color = theme as unknown as Record<string, string>
  it('draws an edge that is visible on the page and on cards', () => {
    expect(theme.cards).toHaveLength(2)
    for (const around of [color.bg, ...theme.cards]) expect(contrast(color.line, around)).toBeGreaterThanOrEqual(1.5)
  })
  it('separates the groove from the page and the selected item from the groove', () => {
    expect(contrast(color.well, color.bg)).toBeGreaterThanOrEqual(1.15)
    expect(Math.max(contrast(color.selected, color.well), contrast(color.line, color.well))).toBeGreaterThanOrEqual(1.5)
  })
  it('keeps text readable on the selected item', () => {
    expect(contrast(color['selected-ink'], color.selected)).toBeGreaterThanOrEqual(4.5)
  })
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Where each card of the server overview is placed. Every card is in exactly one of the two lists, so moving one
 *     never hides it or shows it twice.
 * JA: サーバーの「概要」に置くカードの配置。どのカードも必ず 2 つの一覧のどちらか一方だけに入れるため、移動しても
 *     消えたり二重に表示されたりしない。
 */
export const OVERVIEW_PLACES = ['top', 'details'] as const
export type OverviewPlace = (typeof OVERVIEW_PLACES)[number]

const DEFAULT_CARDS = {
  top: ['now', 'invite', 'care', 'backup'],
  details: ['basics', 'tps', 'players', 'cpu', 'memory', 'java_memory', 'java_cleanup', 'tile_entities', 'chunks'],
} as const

export type OverviewCardId = (typeof DEFAULT_CARDS)[OverviewPlace][number]
export type OverviewLayout = Record<OverviewPlace, OverviewCardId[]>

export const defaultOverviewLayout = (): OverviewLayout => ({ top: [...DEFAULT_CARDS.top], details: [...DEFAULT_CARDS.details] })

const KNOWN = new Set<string>([...DEFAULT_CARDS.top, ...DEFAULT_CARDS.details])

/**
 * EN: Turn stored data into a usable layout. Unknown and repeated cards are dropped, and cards missing from it (for
 *     example added by an update) go to their initial place.
 * JA: 保存された内容を、使える配置に整える。知らないカードと重複は取り除き、更新で増えたカードなど足りないものは
 *     初期の置き場所へ加える。
 */
export function normalizeOverviewLayout(stored: unknown): OverviewLayout {
  if (!stored || typeof stored !== 'object') return defaultOverviewLayout()
  const seen = new Set<string>()
  const pick = (place: OverviewPlace) => {
    const list = (stored as Record<string, unknown>)[place]
    return (Array.isArray(list) ? list : []).filter((id): id is OverviewCardId => {
      if (typeof id !== 'string' || !KNOWN.has(id) || seen.has(id)) return false
      seen.add(id)
      return true
    })
  }
  const layout: OverviewLayout = { top: pick('top'), details: pick('details') }
  if (seen.size === 0) return defaultOverviewLayout()
  for (const place of OVERVIEW_PLACES) layout[place].push(...DEFAULT_CARDS[place].filter((id) => !seen.has(id)))
  return layout
}

/** EN: Move a card to a position in either list. JA: カードを、どちらかの一覧の指定した位置へ移す。 */
export function moveOverviewCard(layout: OverviewLayout, id: OverviewCardId, place: OverviewPlace, index: number): OverviewLayout {
  const next: OverviewLayout = { top: layout.top.filter((item) => item !== id), details: layout.details.filter((item) => item !== id) }
  next[place].splice(Math.max(0, Math.min(index, next[place].length)), 0, id)
  return next
}

export const sameOverviewLayout = (a: OverviewLayout, b: OverviewLayout): boolean =>
  OVERVIEW_PLACES.every((place) => a[place].length === b[place].length && a[place].every((id, index) => id === b[place][index]))

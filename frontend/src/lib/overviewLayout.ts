// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Where each card of the server overview is placed. Every card is in exactly one of the two lists, so moving one
 *     never hides it or shows it twice. `wide` names the cards that take the full width on larger screens.
 * JA: サーバーの「概要」に置くカードの配置。どのカードも必ず 2 つの一覧のどちらか一方だけに入れるため、移動しても
 *     消えたり二重に表示されたりしない。`wide` は、広い画面で全幅にするカードを表す。
 */
export const OVERVIEW_PLACES = ['top', 'details'] as const
export type OverviewPlace = (typeof OVERVIEW_PLACES)[number]

const DEFAULT_CARDS = {
  top: ['now', 'invite', 'care', 'backup'],
  details: ['basics', 'tps', 'players', 'cpu', 'memory', 'java_memory', 'java_cleanup', 'tile_entities', 'chunks'],
} as const

export type OverviewCardId = (typeof DEFAULT_CARDS)[OverviewPlace][number]
export type OverviewLayout = Record<OverviewPlace | 'wide', OverviewCardId[]>
/** EN: A layout the user has named. JA: 利用者が名前を付けて保存した配置。 */
export interface OwnOverviewPreset { name: string; layout: OverviewLayout }

const ALL_CARDS: readonly OverviewCardId[] = [...DEFAULT_CARDS.top, ...DEFAULT_CARDS.details]
const KNOWN = new Set<string>(ALL_CARDS)
const DEFAULT_WIDE: readonly OverviewCardId[] = ['basics']

/** EN: How many named layouts one account can keep. JA: 1 つのアカウントに保存できる、名前付きの配置の数。 */
export const MAX_OWN_PRESETS = 5
export const MAX_PRESET_NAME = 40

const PRESETS = {
  basic: { top: DEFAULT_CARDS.top, wide: [] },
  monitoring: { top: ['now', 'tps', 'players', 'cpu', 'memory', 'basics'], wide: ['now'] },
  friends: { top: ['now', 'invite', 'players'], wide: ['players'] },
  minimal: { top: ['now'], wide: ['now'] },
  all: { top: ALL_CARDS, wide: [] },
} as const satisfies Record<string, { top: readonly OverviewCardId[]; wide: readonly OverviewCardId[] }>

export type OverviewPresetId = keyof typeof PRESETS
export const OVERVIEW_PRESETS = Object.keys(PRESETS) as OverviewPresetId[]

/** EN: Everything a preset does not put on top is folded, so no card is ever lost. JA: 上に出さないカードはすべて折りたたみに入れるため、消えるカードはない。 */
export function presetOverviewLayout(id: OverviewPresetId): OverviewLayout {
  const top: readonly OverviewCardId[] = PRESETS[id].top
  return {
    top: [...top],
    details: ALL_CARDS.filter((card) => !top.includes(card)),
    wide: inCardOrder([...DEFAULT_WIDE, ...PRESETS[id].wide]),
  }
}

export const defaultOverviewLayout = (): OverviewLayout => presetOverviewLayout('basic')

const inCardOrder = (ids: readonly string[]): OverviewCardId[] => ALL_CARDS.filter((id) => ids.includes(id))

/**
 * EN: Turn stored data into a usable layout. Unknown and repeated cards are dropped, cards missing from it (for
 *     example new in an update) go to their initial place, and missing widths are the initial ones.
 * JA: 保存された内容を、使える配置に整える。知らないカードと重複は取り除き、更新で増えたカードなど足りないものは
 *     初期の置き場所へ加える。横幅の指定がない場合は初期の幅にする。
 */
export function normalizeOverviewLayout(stored: unknown): OverviewLayout {
  if (!stored || typeof stored !== 'object') return defaultOverviewLayout()
  const { wide } = stored as Record<string, unknown>
  const seen = new Set<string>()
  const pick = (place: OverviewPlace) => {
    const list = (stored as Record<string, unknown>)[place]
    return (Array.isArray(list) ? list : []).filter((id): id is OverviewCardId => {
      if (typeof id !== 'string' || !KNOWN.has(id) || seen.has(id)) return false
      seen.add(id)
      return true
    })
  }
  const layout: OverviewLayout = { top: pick('top'), details: pick('details'), wide: inCardOrder(Array.isArray(wide) ? wide : DEFAULT_WIDE) }
  if (seen.size === 0) return defaultOverviewLayout()
  for (const place of OVERVIEW_PLACES) layout[place].push(...DEFAULT_CARDS[place].filter((id) => !seen.has(id)))
  return layout
}

/** EN: Named layouts as stored, leaving out damaged ones. JA: 保存された名前付きの配置。壊れているものは除く。 */
export function normalizeOwnPresets(stored: unknown): OwnOverviewPreset[] {
  return (Array.isArray(stored) ? stored : [])
    .filter((item) => item && typeof item.name === 'string' && item.name)
    .map((item) => ({ name: item.name, layout: normalizeOverviewLayout(item.layout) }))
}

/** EN: Move a card to a position in either list. JA: カードを、どちらかの一覧の指定した位置へ移す。 */
export function moveOverviewCard(layout: OverviewLayout, id: OverviewCardId, place: OverviewPlace, index: number): OverviewLayout {
  const next: OverviewLayout = { ...layout, top: layout.top.filter((item) => item !== id), details: layout.details.filter((item) => item !== id) }
  next[place].splice(Math.max(0, Math.min(index, next[place].length)), 0, id)
  return next
}

export const toggleOverviewWidth = (layout: OverviewLayout, id: OverviewCardId): OverviewLayout =>
  ({ ...layout, wide: inCardOrder(layout.wide.includes(id) ? layout.wide.filter((item) => item !== id) : [...layout.wide, id]) })

export const sameOverviewLayout = (a: OverviewLayout, b: OverviewLayout): boolean =>
  ([...OVERVIEW_PLACES, 'wide'] as const).every((key) => a[key].join() === b[key].join())

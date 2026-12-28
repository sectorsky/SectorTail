// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Matching shared by every settings search.
 * JA: 設定の検索で共通に使う照合処理。
 */

export interface SearchableSetting {
  id: string
  labelKey: string
  /** EN: Words people may type instead of the label, including the technical name. JA: 見出しのほかに入力されそうな言葉。技術的な名前も含む。 */
  words: string
}

const normalize = (text: string) => text.normalize('NFKC').toLowerCase()

/** EN: Entries containing every typed word, best label match first. JA: 入力した言葉をすべて含む設定を、見出しが近い順に返す。 */
export function rankSettings<T extends SearchableSetting>(entries: readonly T[], query: string, t: (key: string) => string, limit = 8): T[] {
  const terms = normalize(query).split(/\s+/).filter(Boolean)
  if (terms.length === 0) return []
  const score = (entry: T): number => {
    const label = normalize(t(entry.labelKey))
    const text = `${label} ${normalize(entry.words)}`
    if (!terms.every((term) => text.includes(term))) return 0
    return label.startsWith(terms[0]) ? 3 : label.includes(terms[0]) ? 2 : 1
  }
  return entries
    .map((entry) => ({ entry, rank: score(entry) }))
    .filter(({ rank }) => rank > 0)
    .sort((a, b) => b.rank - a.rank)
    .slice(0, limit)
    .map(({ entry }) => entry)
}

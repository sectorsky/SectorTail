'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: ANSI SGR and regex/substring highlight rendering helpers for the live console viewer.
 * JA: ライブコンソールビューア向けの ANSI SGR カラー展開および検索ハイライト描画ヘルパー。
 */

import { parseAnsiSegments, stripAnsi } from '@/lib/ansiParser'

/**
 * EN: Build a safe RegExp (literal or regex pattern) returning compile error text when invalid.
 * JA: 検索文字列から安全な RegExp を構築し、不正な正規表現の場合はエラー文字列を返す。
 */
export function buildConsoleSearchRegex(
  query: string,
  useRegex: boolean,
): { regex: RegExp | null; error: string | null } {
  const q = query.trim()
  if (!q) return { regex: null, error: null }
  try {
    const pattern = useRegex ? q : q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    return { regex: new RegExp(pattern, 'gi'), error: null }
  } catch (err: any) {
    return { regex: null, error: err?.message || 'Invalid regex' }
  }
}

/**
 * EN: Render highlighted matches inside a plain-text substring.
 * JA: プレーンテキスト部分文字列内の一致箇所をハイライト描画する。
 */
function HighlightedSegment({
  text,
  searchRegex,
  isCurrentMatch,
  baseClass,
}: {
  text: string
  searchRegex: RegExp | null
  isCurrentMatch: boolean
  baseClass?: string
}) {
  if (!searchRegex || !text) {
    return <span className={baseClass || undefined}>{text}</span>
  }
  const splitRe = new RegExp(`(${searchRegex.source})`, 'gi')
  const parts = text.split(splitRe)
  const testRe = new RegExp(`^(?:${searchRegex.source})$`, 'i')
  return (
    <span className={baseClass || undefined}>
      {parts.map((part, idx) =>
        part && testRe.test(part) ? (
          <mark
            key={idx}
            className={`rounded px-0.5 font-bold ${
              isCurrentMatch
                ? 'bg-orange-300 text-black dark:bg-orange-400 dark:text-gray-950'
                : 'bg-yellow-200 text-black dark:bg-yellow-300/90 dark:text-gray-950'
            }`}
          >
            {part}
          </mark>
        ) : (
          <span key={idx}>{part}</span>
        ),
      )}
    </span>
  )
}

/**
 * EN: Render one console line with optional ANSI SGR styling and highlighted search matches.
 * JA: ANSI SGR スタイリングの有効/無効および検索一致ハイライトを適用してコンソール 1 行を描画する。
 */
export function ConsoleLineContent({
  line,
  showAnsiColors,
  searchRegex,
  isCurrentMatch,
}: {
  line: string
  showAnsiColors: boolean
  searchRegex: RegExp | null
  isCurrentMatch: boolean
}) {
  if (!showAnsiColors) {
    return (
      <HighlightedSegment
        text={stripAnsi(line)}
        searchRegex={searchRegex}
        isCurrentMatch={isCurrentMatch}
      />
    )
  }
  const segments = parseAnsiSegments(line)
  return (
    <span>
      {segments.map((seg, idx) => (
        <HighlightedSegment
          key={idx}
          text={seg.text}
          baseClass={seg.className}
          searchRegex={searchRegex}
          isCurrentMatch={isCurrentMatch}
        />
      ))}
    </span>
  )
}

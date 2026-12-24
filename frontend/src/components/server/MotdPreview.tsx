'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shows a MOTD with its formatting. In light mode the text sits on the page's own pastel surface, with colors
 *     darkened to stay readable. The editor instead uses the "game" look, the dark background players actually see.
 * JA: 書式を反映して MOTD を表示する。ライトモードでは画面になじむ淡い背景に置き、文字色を読める濃さに変える。
 *     編集画面では、プレイヤーが実際に見る暗い背景の「game」を使う。
 */
import { useMemo, type CSSProperties } from 'react'
import { MOTD_MAX_LINES, motdColorOnLight, parseMotdToLines, type MotdSegment } from '@/lib/motd'
import { cn } from '@/lib/utils'

interface MotdPreviewProps {
  /** EN: MOTD in internal format (§ notation and real line breaks). JA: 内部表現の MOTD（§ 記法と実際の改行）。 */
  text: string
  /** EN: Shown while the MOTD is empty. JA: MOTD が空のときに表示する文言。 */
  placeholder?: string
  variant?: 'plain' | 'game'
  className?: string
}

const SURFACES = {
  plain: 'border-pastel-blue/60 bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg/70',
  game: 'border-dream-border bg-gradient-to-b from-dream-surface to-dream-bg text-white',
} as const

function segmentStyle(segment: MotdSegment): CSSProperties {
  const lines = [segment.underline && 'underline', segment.strikethrough && 'line-through'].filter(Boolean)
  return {
    '--motd': segment.color,
    '--motd-light': motdColorOnLight(segment.color),
    fontWeight: segment.bold ? 700 : 400,
    fontStyle: segment.italic ? 'italic' : 'normal',
    textDecoration: lines.join(' ') || 'none',
  } as CSSProperties
}

/** EN: Stand-in for the scrambled text (§k) of the game. JA: ゲーム内で文字が変わり続ける表示（§k）の代わり。 */
const scrambled = (char: string) => (char === ' ' ? ' ' : '▒')

export default function MotdPreview({ text, placeholder, variant = 'plain', className }: MotdPreviewProps) {
  const lines = useMemo(() => parseMotdToLines(text || ''), [text])
  const isEmpty = !text || text.replace(/§[0-9a-fk-or]/gi, '').trim() === ''
  const game = variant === 'game'

  return (
    <div className={cn('select-text whitespace-pre-wrap break-words rounded-2xl border-2 px-4 py-2.5 font-mono text-sm leading-6', SURFACES[variant], className)}>
      {isEmpty ? (
        <span className={game ? 'text-gray-300' : 'text-gray-600 dark:text-gray-300'}>{placeholder}</span>
      ) : (
        lines.slice(0, MOTD_MAX_LINES).map((segments, row) => (
          <div key={row} className="min-h-6">
            {segments.map((segment, index) => (
              <span
                key={index}
                style={segmentStyle(segment)}
                className={cn(
                  // EN: The game draws a hard shadow, which keeps dark colors visible on its dark background.
                  // JA: ゲームは文字にくっきりした影を付けており、暗い背景でも濃い色の文字が見えるようになっている。
                  game ? 'text-[color:var(--motd)] [text-shadow:1px_1px_0_rgba(0,0,0,0.75)]' : 'text-[color:var(--motd-light)] dark:text-[color:var(--motd)]',
                )}
              >
                {segment.obfuscated ? scrambled(segment.char) : segment.char}
              </span>
            ))}
          </div>
        ))
      )}
    </div>
  )
}

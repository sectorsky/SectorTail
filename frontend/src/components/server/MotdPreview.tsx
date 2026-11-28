'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft server list MOTD preview renderer simulating in-game formatting and colors.
 * JA: ゲーム内サーバーリスト同等の書式・配色および難読化を再現描画する MOTD プレビューコンポーネント。
 */

import React, { useMemo } from 'react'
import { parseMotdToLines, MotdSegment, MOTD_MAX_LINES } from '@/lib/motd'

interface MotdPreviewProps {
  /**
   * EN: MOTD string in internal format (§ notation + real line breaks).
   * JA: 内部表現形式の MOTD 文字列（§ 記法 + 実改行）。
   */
  text: string
  /**
   * EN: Additional CSS classes for outer container styling.
   * JA: 外枠コンテナに追加適用するスタイルクラス名。
   */
  className?: string
  /**
   * EN: Placeholder text displayed when MOTD is empty.
   * JA: MOTD が空の際に表示する多言語化プレースホルダー文字列。
   */
  placeholder?: string
  /**
   * EN: Visual variant: 'card' for settings preview or 'inline' for header badge.
   * JA: 表示バリアント: 設定画面用の 'card' またはヘッダー用の 'inline'。
   */
  variant?: 'card' | 'inline'
}

/**
 * EN: Builds React inline styles and class names for a parsed MOTD segment.
 * JA: パースされた MOTD セグメントのインラインスタイルおよびクラス名を構築する。
 */
function segmentStyle(seg: MotdSegment): React.CSSProperties {
  const decorations: string[] = []
  if (seg.underline) decorations.push('underline')
  if (seg.strikethrough) decorations.push('line-through')
  return {
    color: seg.color,
    fontWeight: seg.bold ? 700 : 400,
    fontStyle: seg.italic ? 'italic' : 'normal',
    textDecoration: decorations.length ? decorations.join(' ') : 'none',
  }
}

/**
 * EN: Replaces glyphs in obfuscated (§k) text segments simulating Minecraft obfuscation.
 * JA: Minecraft の難読化効果 (§k) を再現するために文字列グリフを置換する。
 */
function obfuscateChar(ch: string): string {
  if (ch === ' ') return ' '
  return '▒'
}

export default function MotdPreview({
  text, className, placeholder, variant = 'card',
}: MotdPreviewProps) {
  const lines = useMemo(() => parseMotdToLines(text || ''), [text])
  const isEmpty = !text || text.replace(/§[0-9a-fk-or]/gi, '').trim() === ''

  // MOTD 背景色を UI 全体に馴染むスレート系に設定し、
  // Minecraft カラーコードの可読性を確保しつつ周囲の面と調和させる。
  // inline はヘッダー用に薄く・コンパクトにし、モバイル時の縦占有を抑える。
  const wrapperCls =
    variant === 'inline'
      ? 'rounded-xl px-3 py-1.5 font-mono text-[13px] leading-5 ' +
        'bg-slate-800/85 text-white border border-slate-700/70 ' +
        'dark:bg-slate-700/45 dark:border-slate-500/35 ' +
        'whitespace-pre-wrap break-words select-text'
      : 'rounded-2xl px-4 py-3 font-mono text-sm leading-6 ' +
        'bg-slate-800/90 text-white border border-slate-700/80 ' +
        'dark:bg-slate-700/50 dark:border-slate-500/40 ' +
        'shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] ' +
        'whitespace-pre-wrap break-words select-text'

  const lineCls = variant === 'inline' ? 'min-h-[1.25rem]' : 'min-h-[1.5rem]'

  return (
    <div
      className={wrapperCls + (className ? ' ' + className : '')}
      // Minecraft の MOTD 表示に倣い文字影を付けて可読性を確保
      style={{ textShadow: '1px 1px 0 rgba(0,0,0,0.75)' }}
    >
      {isEmpty ? (
        <span className="text-slate-300/75 dark:text-slate-300/65" style={{ textShadow: 'none' }}>
          {placeholder || ''}
        </span>
      ) : (
        lines.slice(0, MOTD_MAX_LINES).map((segs, li) => (
          <div key={li} className={lineCls}>
            {segs.length === 0
              ? ' '
              : segs.map((seg, si) => (
                  <span key={si} style={segmentStyle(seg)}>
                    {seg.obfuscated ? obfuscateChar(seg.char) : seg.char}
                  </span>
                ))}
          </div>
        ))
      )}
    </div>
  )
}

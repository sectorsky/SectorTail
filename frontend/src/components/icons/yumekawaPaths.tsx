'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Vector geometry registry for Yumekawa dual-tone gradient icons.
 * JA: ゆめかわツートーングラデーション・ベクターアイコン用の SVG パス定義レジストリ。
 */

import type { ReactNode } from 'react'
import { renderExtraYumekawaMotif } from './yumekawaExtraPaths'

/**
 * EN: Supported Yumekawa pastel/neon semantic tone variants mapped to CSS gradient variables.
 * JA: CSS グラデーション変数にマッピングされる Yumekawa パステル/ネオン配色バリアント。
 */
export type YumekawaTone = 'blue' | 'pink' | 'purple' | 'green' | 'yellow' | 'danger' | 'neutral'

/**
 * EN: Supported vector icon motif names replacing environment-dependent OS emojis.
 * JA: OS 依存絵文字に代えて描画される統一ベクターアイコンの識別子一覧。
 */
export type YumekawaIconName =
  | 'warning'
  | 'info'
  | 'pin'
  | 'package'
  | 'memory'
  | 'disk'
  | 'cpu'
  | 'globe'
  | 'users'
  | 'user'
  | 'shield'
  | 'lock'
  | 'unlock'
  | 'key'
  | 'sparkle'
  | 'rocket'
  | 'clock'
  | 'hourglass'
  | 'refresh'
  | 'plus'
  | 'minus'
  | 'trash'
  | 'edit'
  | 'play'
  | 'stop'
  | 'kill'
  | 'check'
  | 'x'
  | 'link'
  | 'terminal'
  | 'megaphone'
  | 'lightbulb'
  | 'chart'
  | 'heatmap'
  | 'calendar'
  | 'database'
  | 'antenna'
  | 'gear'
  | 'compare'
  | 'ban'
  | 'phone_off'

/**
 * EN: Render rounded Yumekawa SVG geometry for the requested motif and gradient ID.
 * JA: 指定されたモチーフとグラデーション ID に基づいて丸みと光沢のある SVG 形状を描画します。
 */
export function renderYumekawaMotif(name: YumekawaIconName, gradId: string): ReactNode {
  const fill = `url(#${gradId})`
  const gloss = 'var(--yk-gloss)'

  switch (name) {
    case 'warning':
      return (
        <>
          <path d="M10.4 3.8a1.9 1.9 0 0 1 3.2 0l7.6 13.1A1.9 1.9 0 0 1 19.6 20H4.4a1.9 1.9 0 0 1-1.6-2.9Z" fill={fill} />
          <path d="M12 8.5v4.5" stroke={gloss} strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="12" cy="16.2" r="1.2" fill={gloss} />
        </>
      )
    case 'info':
      return (
        <>
          <circle cx="12" cy="12" r="9.5" fill={fill} />
          <circle cx="12" cy="7.8" r="1.25" fill={gloss} />
          <path d="M12 11.2v5.2" stroke={gloss} strokeWidth="2.3" strokeLinecap="round" />
        </>
      )
    case 'pin':
      return (
        <>
          <path d="M12 2.5a6.8 6.8 0 0 0-6.8 6.8c0 4.9 6.8 12.2 6.8 12.2s6.8-7.3 6.8-12.2A6.8 6.8 0 0 0 12 2.5Z" fill={fill} />
          <circle cx="12" cy="9.2" r="2.7" fill={gloss} />
        </>
      )
    case 'package':
      return (
        <>
          <path d="M12 2.6 20.2 7v10L12 21.4 3.8 17V7L12 2.6Z" fill={fill} />
          <path d="M4.2 7.4 12 11.7l7.8-4.3" fill="none" stroke={gloss} strokeWidth="1.8" strokeLinejoin="round" />
          <path d="M12 11.7v9.3" stroke={gloss} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )
    case 'memory':
      return (
        <>
          <path d="M5 3.5h10.8L19.5 7v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5Z" fill={fill} />
          <rect x="7" y="4.8" width="7" height="4.4" rx="1" fill={gloss} />
          <rect x="6.5" y="13" width="11" height="5.5" rx="1.4" fill={gloss} />
        </>
      )
    case 'disk':
      return (
        <>
          <circle cx="12" cy="12" r="9.5" fill={fill} />
          <circle cx="12" cy="12" r="3.4" fill={gloss} />
          <path d="M6.8 7.5a7 7 0 0 1 4.2-2" stroke={gloss} strokeWidth="1.6" strokeLinecap="round" fill="none" />
        </>
      )
    case 'cpu':
      return (
        <>
          <path d="M9 3v2M15 3v2M9 19v2M15 19v2M3 9h2M3 15h2M19 9h2M19 15h2" stroke={fill} strokeWidth="2" strokeLinecap="round" />
          <rect x="5" y="5" width="14" height="14" rx="3.5" fill={fill} />
          <rect x="8.8" y="8.8" width="6.4" height="6.4" rx="1.5" fill={gloss} />
        </>
      )
    case 'globe':
      return (
        <>
          <circle cx="12" cy="12" r="9.2" fill={fill} />
          <ellipse cx="12" cy="12" rx="4.2" ry="9" fill="none" stroke={gloss} strokeWidth="1.6" />
          <path d="M3.4 9.5h17.2M3.4 14.5h17.2" stroke={gloss} strokeWidth="1.5" strokeLinecap="round" />
        </>
      )
    case 'users':
      return (
        <>
          <circle cx="9.2" cy="8.2" r="3.4" fill={fill} />
          <path d="M3.2 19.2c0-3 2.7-5.2 6-5.2s6 2.2 6 5.2Z" fill={fill} />
          <circle cx="16.2" cy="9" r="2.6" fill={fill} fillOpacity="0.82" />
          <path d="M15.4 14.5c2.6.3 5.4 1.9 5.4 4.7h-4.4" fill={fill} fillOpacity="0.82" />
        </>
      )
    case 'user':
      return (
        <>
          <circle cx="12" cy="8" r="4" fill={fill} />
          <path d="M4.5 20c0-3.7 3.4-6.3 7.5-6.3s7.5 2.6 7.5 6.3Z" fill={fill} />
          <circle cx="10.8" cy="7" r="1" fill={gloss} />
        </>
      )
    case 'shield':
      return (
        <>
          <path d="M12 2.4 19.6 5.4v6.1c0 4.8-3.3 8.5-7.6 10.1-4.3-1.6-7.6-5.3-7.6-10.1V5.4L12 2.4Z" fill={fill} />
          <path d="M9.4 12.2 11.3 14l3.7-4" fill="none" stroke={gloss} strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )
    case 'lock':
      return (
        <>
          <path d="M8 10V7.6a4 4 0 0 1 8 0V10" fill="none" stroke={fill} strokeWidth="2.4" strokeLinecap="round" />
          <rect x="4.8" y="10" width="14.4" height="11" rx="3.2" fill={fill} />
          <circle cx="12" cy="15.2" r="1.6" fill={gloss} />
        </>
      )
    case 'unlock':
      return (
        <>
          <path d="M8.2 10V7.5a3.8 3.8 0 0 1 7.3-1.5" fill="none" stroke={fill} strokeWidth="2.4" strokeLinecap="round" />
          <rect x="4.8" y="10" width="14.4" height="11" rx="3.2" fill={fill} />
          <circle cx="12" cy="15.2" r="1.6" fill={gloss} />
        </>
      )
    case 'key':
      return (
        <>
          <circle cx="8" cy="14" r="4.6" fill={fill} />
          <circle cx="7.4" cy="13.4" r="1.6" fill={gloss} />
          <path d="M12 12.5 20.5 4M17.5 7l2.5 2.5M15 9.5l2 2" stroke={fill} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )
    case 'sparkle':
      return (
        <>
          <path d="M12 2.2c.6 5 4.2 8.6 9.2 9.2-5 .6-8.6 4.2-9.2 9.2-.6-5-4.2-8.6-9.2-9.2 5-.6 8.6-4.2 9.2-9.2Z" fill={fill} />
          <circle cx="18.8" cy="5.4" r="1.5" fill={fill} />
          <circle cx="5.5" cy="18.2" r="1.2" fill={gloss} />
        </>
      )
    case 'rocket':
      return (
        <>
          <path d="M14.5 3.2c3.2-.3 5.8.2 6.3.7.5.5 1 3.1.7 6.3-1 3.5-4.5 6.8-8.2 8.2l-5-5c1.4-3.7 4.7-7.2 8.2-10.2Z" fill={fill} />
          <path d="M8.5 13.5 5 14l-2-2.5 4.5-1.5M10.5 15.5l-.5 3.5 2.5 2 1.5-4.5" fill={fill} fillOpacity="0.82" />
          <circle cx="15" cy="9" r="2" fill={gloss} />
        </>
      )
    case 'clock':
      return (
        <>
          <circle cx="12" cy="12" r="9.4" fill={fill} />
          <path d="M12 7v5.2l3.4 2" fill="none" stroke={gloss} strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )
    case 'hourglass':
      return (
        <>
          <path d="M6.2 3.4h11.6M6.2 20.6h11.6" stroke={fill} strokeWidth="2.4" strokeLinecap="round" />
          <path d="M7.5 4.4h9c0 3.7-2.6 5.8-4.5 7.6 1.9 1.8 4.5 3.9 4.5 7.6h-9c0-3.7 2.6-5.8 4.5-7.6-1.9-1.8-4.5-3.9-4.5-7.6Z" fill={fill} />
          <path d="M9.6 18h4.8" stroke={gloss} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )
    case 'refresh':
      return (
        <path
          d="M19.2 9A7.8 7.8 0 0 0 5.6 7.4M4.8 15A7.8 7.8 0 0 0 18.4 16.6M19.5 4.5V9h-4.5M4.5 19.5V15H9"
          fill="none"
          stroke={fill}
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      )
    case 'plus':
      return (
        <>
          <rect x="3" y="3" width="18" height="18" rx="6" fill={fill} />
          <path d="M12 7.5v9M7.5 12h9" stroke={gloss} strokeWidth="2.4" strokeLinecap="round" />
        </>
      )
    default:
      return renderExtraYumekawaMotif(name, fill, gloss)
  }
}

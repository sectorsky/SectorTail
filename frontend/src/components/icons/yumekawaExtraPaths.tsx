'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Extended Yumekawa SVG motif geometry definitions split cleanly to satisfy modular file-size limits.
 * JA: ファイルサイズ規約に基づき分離された Yumekawa 拡張モチーフ用 SVG パス定義。
 */

import type { ReactNode } from 'react'
import type { YumekawaIconName } from './yumekawaPaths'

/**
 * EN: Render extended Yumekawa vector geometry for management, analytics, and action motifs.
 * JA: 管理・分析・操作系モチーフの Yumekawa ベクター形状を描画します。
 */
export function renderExtraYumekawaMotif(name: YumekawaIconName, fill: string, gloss: string): ReactNode {
  switch (name) {
    case 'minus':
      return (
        <>
          <circle cx="12" cy="12" r="9" fill={fill} />
          <path d="M7.8 12h8.4" stroke={gloss} strokeWidth="2.4" strokeLinecap="round" />
        </>
      )
    case 'trash':
      return (
        <>
          <path d="M4.5 6.8h15M9.2 4h5.6" stroke={fill} strokeWidth="2.3" strokeLinecap="round" />
          <path d="M6.4 8.2h11.2l-1 11.4a1.8 1.8 0 0 1-1.8 1.6H9.2a1.8 1.8 0 0 1-1.8-1.6Z" fill={fill} />
          <path d="M10.2 11.5v5.5M13.8 11.5v5.5" stroke={gloss} strokeWidth="1.7" strokeLinecap="round" />
        </>
      )
    case 'edit':
      return (
        <>
          <path d="M16.2 3.5a2.4 2.4 0 0 1 3.4 3.4L8.8 17.7l-4.6 1.2 1.2-4.6Z" fill={fill} />
          <path d="M14.4 5.3 18.7 9.6" stroke={gloss} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )
    case 'play':
      return (
        <>
          <circle cx="12" cy="12" r="9.4" fill={fill} />
          <path d="M10 8.2 16.5 12 10 15.8Z" fill={gloss} stroke={gloss} strokeWidth="1.4" strokeLinejoin="round" />
        </>
      )
    case 'stop':
      return (
        <>
          <circle cx="12" cy="12" r="9.4" fill={fill} />
          <rect x="8.6" y="8.6" width="6.8" height="6.8" rx="1.6" fill={gloss} />
        </>
      )
    case 'kill':
      return (
        <>
          <polygon points="8.2,2.8 15.8,2.8 21.2,8.2 21.2,15.8 15.8,21.2 8.2,21.2 2.8,15.8 2.8,8.2" fill={fill} />
          <path d="M13 6.8 9.2 12.6h3.2l-1 4.6 3.8-5.8h-3.2Z" fill={gloss} />
        </>
      )
    case 'check':
      return (
        <>
          <circle cx="12" cy="12" r="9.4" fill={fill} />
          <path d="M7.8 12.4 10.6 15.2l5.8-6.2" fill="none" stroke={gloss} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )
    case 'x':
      return (
        <>
          <circle cx="12" cy="12" r="9.4" fill={fill} />
          <path d="M8.8 8.8 15.2 15.2M15.2 8.8 8.8 15.2" stroke={gloss} strokeWidth="2.3" strokeLinecap="round" />
        </>
      )
    case 'link':
      return (
        <path
          d="M9.6 14.4a4.2 4.2 0 0 1 0-6l2.4-2.4a4.2 4.2 0 1 1 6 6l-1.3 1.3M14.4 9.6a4.2 4.2 0 0 1 0 6l-2.4 2.4a4.2 4.2 0 1 1-6-6l1.3-1.3"
          fill="none"
          stroke={fill}
          strokeWidth="2.5"
          strokeLinecap="round"
        />
      )
    case 'terminal':
      return (
        <>
          <rect x="3" y="4.2" width="18" height="15.6" rx="3.8" fill={fill} />
          <path d="M7.2 9.4 10.6 12l-3.4 2.6M12.4 14.8h4.2" fill="none" stroke={gloss} strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
        </>
      )
    case 'megaphone':
      return (
        <>
          <path d="M4.2 10.2h4l9.6-4.7v13L8.2 13.8h-4a1.6 1.6 0 0 1-1.6-1.8 1.6 1.6 0 0 1 1.6-1.8Z" fill={fill} />
          <path d="M7 14l1.5 4.8" stroke={fill} strokeWidth="2.4" strokeLinecap="round" />
          <path d="M20 9.4a4 4 0 0 1 0 5.2" fill="none" stroke={fill} strokeWidth="2" strokeLinecap="round" />
        </>
      )
    case 'lightbulb':
      return (
        <>
          <path d="M12 2.6a6.4 6.4 0 0 0-4.2 11.2c.8.8 1.4 1.8 1.6 2.8h5.2c.2-1 .8-2 1.6-2.8A6.4 6.4 0 0 0 12 2.6Z" fill={fill} />
          <path d="M9.6 19.2h4.8M10.4 21.4h3.2" stroke={fill} strokeWidth="2.1" strokeLinecap="round" />
          <circle cx="10.2" cy="7.2" r="1.4" fill={gloss} />
        </>
      )
    case 'chart':
      return (
        <>
          <rect x="4" y="13" width="4" height="7.5" rx="1.6" fill={fill} />
          <rect x="10" y="8" width="4" height="12.5" rx="1.6" fill={fill} />
          <rect x="16" y="4" width="4" height="16.5" rx="1.6" fill={fill} />
        </>
      )
    case 'heatmap':
      return (
        <>
          <rect x="3.5" y="3.5" width="7.5" height="7.5" rx="2.2" fill={fill} />
          <rect x="13" y="3.5" width="7.5" height="7.5" rx="2.2" fill={fill} fillOpacity="0.65" />
          <rect x="3.5" y="13" width="7.5" height="7.5" rx="2.2" fill={fill} fillOpacity="0.78" />
          <rect x="13" y="13" width="7.5" height="7.5" rx="2.2" fill={fill} />
        </>
      )
    case 'calendar':
      return (
        <>
          <rect x="3.5" y="5" width="17" height="15.5" rx="3.5" fill={fill} />
          <path d="M8 3v3.5M16 3v3.5M4.5 9.8h15" stroke={gloss} strokeWidth="2" strokeLinecap="round" />
          <circle cx="12" cy="14.8" r="1.8" fill={gloss} />
        </>
      )
    case 'database':
      return (
        <>
          <ellipse cx="12" cy="6.2" rx="7.6" ry="3.2" fill={fill} />
          <path d="M4.4 6.2v11.6c0 1.8 3.4 3.2 7.6 3.2s7.6-1.4 7.6-3.2V6.2" fill={fill} fillOpacity="0.88" />
          <path d="M4.8 12c0 1.6 3.2 2.8 7.2 2.8s7.2-1.2 7.2-2.8" fill="none" stroke={gloss} strokeWidth="1.6" />
        </>
      )
    case 'antenna':
      return (
        <>
          <path d="M12 10.5v9.8M8.8 20.3h6.4" stroke={fill} strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="12" cy="9.5" r="2.2" fill={fill} />
          <path d="M7.4 13.8a6.2 6.2 0 0 1 0-8.6M16.6 5.2a6.2 6.2 0 0 1 0 8.6" fill="none" stroke={fill} strokeWidth="2.1" strokeLinecap="round" />
        </>
      )
    case 'gear':
      return (
        <>
          <path d="M12 2.8v2M12 19.2v2M4.8 6l1.5 1.5M17.7 16.5l1.5 1.5M2.8 12h2M19.2 12h2M4.8 18l1.5-1.5M17.7 7.5 19.2 6" stroke={fill} strokeWidth="2.8" strokeLinecap="round" />
          <circle cx="12" cy="12" r="6.2" fill={fill} />
          <circle cx="12" cy="12" r="2.5" fill={gloss} />
        </>
      )
    case 'compare':
      return (
        <path
          d="M7 4.8v14.4M7 4.8 4 7.8M7 4.8l3 3M17 19.2V4.8M17 19.2l-3-3M17 19.2l3-3"
          fill="none"
          stroke={fill}
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      )
    case 'ban':
      return (
        <>
          <circle cx="12" cy="12" r="9.2" fill="none" stroke={fill} strokeWidth="2.6" />
          <path d="M6.2 17.8 17.8 6.2" stroke={fill} strokeWidth="2.6" strokeLinecap="round" />
        </>
      )
    case 'phone_off':
      return (
        <>
          <rect x="6.5" y="3" width="11" height="18" rx="2.8" fill={fill} fillOpacity="0.88" />
          <path d="M4.5 4.5 19.5 19.5" stroke={gloss} strokeWidth="2.3" strokeLinecap="round" />
        </>
      )
    default:
      return null
  }
}

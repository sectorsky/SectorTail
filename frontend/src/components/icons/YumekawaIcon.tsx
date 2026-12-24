'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified pastel vector icon components using theme gradient CSS variables.
 * JA: テーマの CSS グラデーション変数を参照し、環境差のないパステル造形を提供するゆめかわ調アイコンコンポーネント。
 */

import { useId } from 'react'
import { renderYumekawaMotif, type YumekawaIconName, type YumekawaTone } from './yumekawaPaths'

export type { YumekawaIconName, YumekawaTone }

/**
 * EN: Props for the YumekawaIcon vector SVG component.
 * JA: YumekawaIcon ベクター SVG コンポーネントのプロパティ。
 */
export interface YumekawaIconProps {
  /** EN: Motif name to render. JA: 描画するベクターモチーフ名。 */
  name: YumekawaIconName
  /** EN: Pastel/neon color tone variant. JA: パステル/ネオン配色バリアント。 */
  tone?: YumekawaTone
  /** EN: Square viewport pixel dimensions. JA: SVG アイコンの幅・高さ (px)。 */
  size?: number
  /** EN: Optional Tailwind CSS classes. JA: 追加適用する CSS クラス。 */
  className?: string
  /** EN: Accessibility title or decorative hidden marker. JA: 装飾用途時は true (既定)、意味を持つ場合はラベルを指定。 */
  label?: string
}

/**
 * EN: Render a pastel dual-tone gradient SVG icon that adapts automatically to light and dark themes.
 * JA: ライト・ダーク両テーマに追従するゆめかわ調パステルグラデーション付きベクターアイコンを描画します。
 */
export function YumekawaIcon({
  name,
  tone = 'blue',
  size = 18,
  className = '',
  label,
}: YumekawaIconProps) {
  // EN: Generate a React-scoped gradient ID to prevent SVG <defs> ID collisions across multiple instances.
  // JA: 複数アイコン同時描画時の SVG <defs> ID 衝突を防ぐため、インスタンス固有の ID を生成する。
  const rawId = useId()
  const gradId = `yk-${name}-${rawId.replace(/[^a-zA-Z0-9_-]/g, '')}`

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden={label ? undefined : true}
      aria-label={label}
      role={label ? 'img' : undefined}
      className={`inline-block shrink-0 align-middle drop-shadow-xs ${className}`}
    >
      <defs>
        <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={`var(--yk-${tone}-from)`} />
          <stop offset="100%" stopColor={`var(--yk-${tone}-to)`} />
        </linearGradient>
      </defs>
      {renderYumekawaMotif(name, gradId)}
    </svg>
  )
}

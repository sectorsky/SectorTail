'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified Yumekawa pastel vector icon components using theme gradient CSS variables.
 * JA: テーマの CSS グラデーション変数を参照し、環境差のないパステル造形を提供する Yumekawa アイコンコンポーネント。
 */

import { useId } from 'react'
import type { ReactNode } from 'react'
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
 * EN: Render a Yumekawa dual-tone gradient SVG icon that adapts automatically to light and dark themes.
 * JA: ライト・ダーク両テーマに追従するパステルグラデーション付き Yumekawa ベクターアイコンを描画します。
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

/**
 * EN: Puffy rounded badge wrapper framing a Yumekawa or Lucide icon for section headings and modal titles.
 * JA: セクション見出しやモーダルタイトル向けに、アイコンをパステル角丸タイルへ収める統一バッジラッパー。
 */
export function YumekawaBadge({
  children,
  tone = 'blue',
  className = '',
}: {
  children: ReactNode
  tone?: YumekawaTone
  className?: string
}) {
  const bgCls: Record<YumekawaTone, string> = {
    blue: 'bg-pastel-blue/25 border-pastel-blue/40 dark:bg-dream-neon-blue/15 dark:border-dream-neon-blue/30',
    pink: 'bg-pastel-pink/25 border-pastel-pink/40 dark:bg-dream-neon-pink/15 dark:border-dream-neon-pink/30',
    purple: 'bg-pastel-purple/25 border-pastel-purple/40 dark:bg-dream-neon-purple/15 dark:border-dream-neon-purple/30',
    green: 'bg-pastel-green/30 border-pastel-green/50 dark:bg-dream-neon-green/15 dark:border-dream-neon-green/30',
    yellow: 'bg-pastel-yellow/40 border-pastel-yellow/60 dark:bg-dream-neon-yellow/15 dark:border-dream-neon-yellow/30',
    danger: 'bg-red-100/80 border-red-200 dark:bg-red-900/30 dark:border-red-700/40',
    neutral: 'bg-gray-100/80 border-gray-200 dark:bg-dream-surface dark:border-dream-border',
  }

  return (
    <span
      aria-hidden="true"
      className={`inline-flex items-center justify-center rounded-xl border p-1.5 shadow-xs shrink-0 ${bgCls[tone]} ${className}`}
    >
      {children}
    </span>
  )
}

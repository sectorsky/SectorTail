'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Original trademark-clean steaming cup SVG icon for the Java runtime management navigation menu.
 * JA: Java ランタイム管理メニュー用の商標に配慮したオリジナル蒸気付きカップ SVG アイコン。
 */

/**
 * EN: Props for JavaCupIcon component matching Lucide icon prop signatures.
 * JA: Lucide アイコンと同一のプロパティシグネチャを持つ JavaCupIcon プロパティ定義。
 */
interface JavaCupIconProps {
  size?: number
  className?: string
}

export function JavaCupIcon({ size = 24, className }: JavaCupIconProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {/* EN: Two steam lines with smooth S-curves. JA: 緩やかな S 字カーブを描く2本の蒸気パス。 */}
      <path d="M9 2.5c-1 1.2-1 2.3 0 3.5" />
      <path d="M13 2c-1 1.2-1 2.3 0 3.5" />
      {/* カップ本体（台形） */}
      <path d="M5 8h12v4a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5V8z" />
      {/* 取っ手 */}
      <path d="M17 9.5h1.5a2.5 2.5 0 0 1 0 5H17" />
      {/* ソーサー（受け皿） */}
      <path d="M4 20h14" />
    </svg>
  )
}

export default JavaCupIcon

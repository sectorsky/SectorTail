'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Contributor avatar component that falls back cleanly to a pastel initial badge when no image is set or loading fails.
 * JA: アバター画像が未設定または読み込み失敗時にパステル調のイニシャルバッジへ崩れずフォールバックするコンポーネント。
 */
import { useEffect, useState } from 'react'
import { isSafeAvatarSource } from '@/components/community/types'

const FALLBACK_GRADIENTS = [
  'from-pastel-pink to-pastel-purple dark:from-dream-neon-pink/70 dark:to-dream-neon-purple/70',
  'from-pastel-blue to-pastel-purple dark:from-dream-neon-blue/70 dark:to-dream-neon-purple/70',
  'from-pastel-green to-pastel-blue dark:from-dream-neon-green/70 dark:to-dream-neon-blue/70',
  'from-pastel-yellow to-pastel-pink dark:from-dream-neon-yellow/70 dark:to-dream-neon-pink/70',
]

function pickGradient(name: string): string {
  let hash = 0
  for (let i = 0; i < name.length; i += 1) {
    hash = (hash * 31 + name.charCodeAt(i)) >>> 0
  }
  return FALLBACK_GRADIENTS[hash % FALLBACK_GRADIENTS.length]
}

function extractInitial(name: string): string {
  const trimmed = name.trim()
  if (!trimmed) return '?'
  return Array.from(trimmed)[0]?.toUpperCase() || '?'
}

export default function ContributorAvatar({
  name,
  avatar,
}: {
  name: string
  avatar?: string | null
}) {
  const [imageError, setImageError] = useState(false)
  const validSrc = isSafeAvatarSource(avatar) ? avatar!.trim() : ''

  useEffect(() => {
    setImageError(false)
  }, [validSrc])

  if (validSrc && !imageError) {
    return (
      <div className="h-14 w-14 flex-shrink-0 overflow-hidden rounded-2xl border border-pastel-blue/30 bg-white/80 shadow-btn dark:border-dream-border dark:bg-dream-surface">
        <img
          src={validSrc}
          alt={name}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setImageError(true)}
          className="h-full w-full object-cover"
        />
      </div>
    )
  }

  return (
    <div
      aria-hidden="true"
      className={`flex h-14 w-14 flex-shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br ${pickGradient(name)} text-xl font-black text-gray-800 shadow-btn dark:text-white`}
    >
      {extractInitial(name)}
    </div>
  )
}

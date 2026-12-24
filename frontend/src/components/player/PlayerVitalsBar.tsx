'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Player vitals display component showing health, food, XP level, and spatial coordinates.
 * JA: 体力、満腹度、経験値レベル、および座標を表示するプレイヤーバイタル表示コンポーネント。
 */

import React from 'react'
import { Heart, Utensils, Sparkles, MapPin } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  health: number
  foodLevel: number
  xpLevel: number
  pos: [number, number, number]
  dimension?: string
}

function formatDimensionBadge(raw: string, t: (key: string) => string): string {
  const norm = raw.toLowerCase()
  if (norm.includes('the_nether') || norm.endsWith(':nether')) return t('player_detail.dim_nether')
  if (norm.includes('the_end') || norm.endsWith(':end')) return t('player_detail.dim_the_end')
  if (norm.includes('overworld')) return t('player_detail.dim_overworld')
  return raw
}

export default function PlayerVitalsBar({
  health,
  foodLevel,
  xpLevel,
  pos,
  dimension,
}: Props) {
  const { t } = useI18n()

  const items = [
    { key: 'health', icon: Heart, color: 'text-rose-500', label: t('player_detail.health'), value: `${health} / 20` },
    { key: 'food', icon: Utensils, color: 'text-amber-600 dark:text-amber-400', label: t('player_detail.food'), value: `${foodLevel} / 20` },
    { key: 'xp', icon: Sparkles, color: 'text-emerald-600 dark:text-emerald-400', label: t('player_detail.xp_level'), value: `Lv. ${xpLevel}` },
    { key: 'pos', icon: MapPin, color: 'text-blue-600 dark:text-dream-neon-blue', label: dimension ? formatDimensionBadge(dimension, t) : t('player_detail.pos'), value: pos.map((n) => Math.round(n)).join(', ') },
  ]

  return (
    <dl className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
      {items.map(({ key, icon: Icon, color, label, value }) => (
        <div key={key} className="flex items-center gap-2.5 rounded-2xl bg-pastel-blue/15 p-3 dark:bg-dream-bg/60">
          <Icon size={19} aria-hidden="true" className={`shrink-0 ${color}`} />
          <div className="min-w-0 leading-tight">
            <dt className="text-xs font-semibold text-gray-600 dark:text-gray-300">{label}</dt>
            <dd className="break-words text-sm font-extrabold tabular-nums text-gray-800 dark:text-white">{value}</dd>
          </div>
        </div>
      ))}
    </dl>
  )
}

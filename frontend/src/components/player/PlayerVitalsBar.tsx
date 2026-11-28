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

  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
      <div className="p-2.5 rounded-xl bg-pastel-pink/10 border border-pastel-pink/20 flex items-center gap-2 text-pastel-pink">
        <Heart size={16} />
        <div className="leading-tight">
          <span className="text-[10px] text-gray-400 block">{t('player_detail.health')}</span>
          <span className="text-xs font-black text-gray-800 dark:text-white">{health} / 20</span>
        </div>
      </div>

      <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center gap-2 text-amber-500">
        <Utensils size={16} />
        <div className="leading-tight">
          <span className="text-[10px] text-gray-400 block">{t('player_detail.food')}</span>
          <span className="text-xs font-black text-gray-800 dark:text-white">{foodLevel} / 20</span>
        </div>
      </div>

      <div className="p-2.5 rounded-xl bg-pastel-mint/20 border border-pastel-mint/30 flex items-center gap-2 text-emerald-600 dark:text-emerald-400">
        <Sparkles size={16} />
        <div className="leading-tight">
          <span className="text-[10px] text-gray-400 block">{t('player_detail.xp_level')}</span>
          <span className="text-xs font-black text-gray-800 dark:text-white">Lv. {xpLevel}</span>
        </div>
      </div>

      <div className="p-2.5 rounded-xl bg-pastel-blue/10 border border-pastel-blue/20 flex items-center gap-2 text-pastel-blue">
        <MapPin size={16} />
        <div className="leading-tight truncate">
          <span className="text-[10px] text-gray-400 block">{t('player_detail.pos')}</span>
          <span className="text-[11px] font-mono font-black text-gray-800 dark:text-white">
            {pos.map((n) => Math.round(n)).join(', ')}
          </span>
          {dimension && (
            <span className="mt-0.5 inline-block rounded-full bg-pastel-purple/30 px-1.5 py-0.2 text-[10px] font-bold text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple">
              {formatDimensionBadge(dimension, t)}
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

'use client'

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
}

export default function PlayerVitalsBar({
  health,
  foodLevel,
  xpLevel,
  pos,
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
        </div>
      </div>
    </div>
  )
}

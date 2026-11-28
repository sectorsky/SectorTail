'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Player gameplay statistics grid display (play time, kills, deaths, damage).
 * JA: プレイヤーのプレイ時間、討伐数、死亡回数、与被ダメージなどの統計カードグリッド表示。
 */

import React from 'react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  stats: Record<string, number>
}

export default function PlayerStatsGrid({ stats }: Props) {
  const { t } = useI18n()

  const statsList = [
    {
      label: t('player_detail.play_time'),
      value: t('player_detail.play_time_hours', {
        hours: Math.floor((stats.play_time_minutes || 0) / 60),
        minutes: (stats.play_time_minutes || 0) % 60,
      }),
    },
    {
      label: t('player_detail.deaths'),
      value: stats.deaths ?? 0,
    },
    {
      label: t('player_detail.mob_kills'),
      value: stats.mob_kills ?? 0,
    },
    {
      label: t('player_detail.player_kills'),
      value: stats.player_kills ?? 0,
    },
    {
      label: t('player_detail.damage_dealt'),
      value: stats.damage_dealt ?? 0,
    },
    {
      label: t('player_detail.damage_taken'),
      value: stats.damage_taken ?? 0,
    },
  ]

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
      {statsList.map((stat, idx) => (
        <div
          key={idx}
          className="p-3 rounded-2xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5 dark:bg-dream-surface/60"
        >
          <span className="text-[11px] text-gray-400 dark:text-gray-500 block">
            {stat.label}
          </span>
          <span className="text-sm font-bold text-gray-800 dark:text-white">
            {stat.value}
          </span>
        </div>
      ))}
    </div>
  )
}

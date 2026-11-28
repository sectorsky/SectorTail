'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Visual section divider separating form-saved settings from instant standalone management tools.
 * JA: フォーム一括保存領域と即時実行ツール領域を視覚的に分離するセクション見出し・区切りコンポーネント。
 */

import { Zap } from 'lucide-react'

interface Props {
  title: string
  subtitle: string
  badgeLabel: string
}

export default function ServerSettingsSectionDivider({ title, subtitle, badgeLabel }: Props) {
  return (
    <div className="pt-4 border-t-2 border-dashed border-pastel-blue/25 dark:border-dream-border/60 space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <Zap size={16} className="text-pastel-blue shrink-0" />
        <h3 className="text-base font-black text-gray-800 dark:text-white">{title}</h3>
        <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-pastel-green/40 text-gray-700 dark:bg-dream-neon-green/15 dark:text-dream-neon-green border border-pastel-green/60 dark:border-dream-neon-green/30">
          {badgeLabel}
        </span>
      </div>
      <p className="text-xs text-gray-500 dark:text-gray-400">{subtitle}</p>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Mobile-friendly list view for player items with un-truncated names, counts, durability, and enchantments.
 * JA: 長いアイテム名も省略せず全文折り返し表示し、個数・耐久値・エンチャントを一覧できるモバイル向けリスト表示コンポーネント。
 */

import React from 'react'
import { Sparkles, Layers } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import PlayerItemIcon, { type IconLoadStatus } from '@/components/player/PlayerItemIcon'
import { getDurabilityInfo } from '@/lib/itemIconRenderer'

interface Props {
  items: (ItemSummary | null)[]
  selectedItem?: ItemSummary | null
  onSelectItem?: (item: ItemSummary) => void
  emptyLabel?: string
  serverId?: string | number
  onIconStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
}

export default function PlayerItemListView({
  items,
  selectedItem,
  onSelectItem,
  emptyLabel,
  serverId,
  onIconStatusChange,
}: Props) {
  const { t } = useI18n()
  const validItems = items.filter((it): it is ItemSummary => it !== null && it.count > 0)

  if (validItems.length === 0) {
    return (
      <div className="py-8 text-center text-xs text-gray-600 dark:text-gray-300 card-puffy bg-pastel-blue/5 dark:bg-dream-surface/40 border border-pastel-blue/20 flex items-center justify-center gap-2">
        <Layers size={14} className="text-pastel-blue/60 shrink-0" />
        <span>{emptyLabel || t('player_detail.inspector_no_selection')}</span>
      </div>
    )
  }

  return (
    <div className="space-y-2 max-h-[360px] overflow-y-auto pr-1">
      {validItems.map((item, idx) => {
        const isSelected =
          selectedItem?.slot === item.slot &&
          (selectedItem?.id === item.id || selectedItem?.item_id === item.item_id)
        const cleanId = (item.item_id || item.raw_id || item.id).replace(/^minecraft:/, '')
        const fullId = item.item_id || item.raw_id || item.id
        const displayName = item.display_name || item.name || cleanId
        const durability = getDurabilityInfo(item.damage, item.max_damage)
        const remainingDurability =
          item.max_damage != null && item.damage != null
            ? Math.max(0, item.max_damage - item.damage)
            : null

        return (
          <button
            key={`${item.slot}-${idx}`}
            type="button"
            onClick={() => onSelectItem?.(item)}
            className={`w-full text-left p-2.5 rounded-2xl transition border flex items-center gap-3 ${
              isSelected
                ? 'border-pastel-blue ring-2 ring-pastel-blue/60 bg-pastel-blue/15 dark:bg-pastel-blue/20 shadow-sm'
                : 'border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface hover:border-pastel-blue/60 hover:bg-pastel-blue/5'
            }`}
          >
            {/* EN: Item Icon Container / JA: アイテムアイコン枠 */}
            <div className="relative w-11 h-11 rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-black/20 p-1 shrink-0 flex items-center justify-center overflow-hidden">
              <PlayerItemIcon
                iconUrl={item.icon_url}
                displayName={displayName}
                size="md"
                onStatusChange={onIconStatusChange}
                serverId={serverId}
                itemId={item.item_id || item.raw_id || item.id}
                renderHash={item.render_hash}
                iconCached={item.icon_cached}
                tintColor={item.tint_color}
              />

              {/* Glint overlay */}
              {item.has_glint && (
                <div className="absolute inset-0 pointer-events-none bg-gradient-to-tr from-purple-500/25 via-pink-400/25 to-transparent animate-pulse" />
              )}

              {/* Mini Durability Bar on Icon */}
              {durability && (
                <div className="absolute bottom-0 left-0 right-0 h-1 bg-black/60">
                  <div
                    className="h-full transition-all"
                    style={{
                      width: `${durability.percent}%`,
                      backgroundColor: durability.colorStyle,
                    }}
                  />
                </div>
              )}
            </div>

            {/* EN: Details Container / JA: 詳細情報領域 */}
            <div className="min-w-0 flex-1 space-y-0.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-black text-gray-800 dark:text-white break-words leading-tight">
                  {displayName}
                </span>
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="text-xs font-bold px-1.5 py-0.5 rounded-md bg-pastel-blue/15 text-blue-600 dark:text-dream-neon-blue">
                    {t('player_detail.slot_number', { slot: item.slot })}
                  </span>
                  <span className="text-xs font-mono font-black text-pink-600 dark:text-dream-neon-pink">
                    x{item.count}
                  </span>
                </div>
              </div>

              {/* Custom Anvil Name */}
              {item.custom_name && item.custom_name !== displayName && (
                <p className="text-xs italic text-pink-600 dark:text-dream-neon-pink break-words">
                  &quot;{item.custom_name}&quot;
                </p>
              )}

              <p className="text-xs font-mono text-gray-600 dark:text-gray-300 break-all leading-tight">
                {fullId}
              </p>

              {/* Durability label */}
              {durability && remainingDurability != null && item.max_damage != null && (
                <div className="flex items-center gap-2 pt-0.5 text-xs text-gray-600 dark:text-gray-300 font-mono">
                  <span>
                    {t('player_detail.durability')}: {remainingDurability}/{item.max_damage} ({durability.percent}%)
                  </span>
                </div>
              )}

              {/* Enchantments badges */}
              {item.enchantments && item.enchantments.length > 0 && (
                <div className="flex flex-wrap gap-1 pt-1">
                  {item.enchantments.map((ench, eIdx) => (
                    <span
                      key={eIdx}
                      className="text-xs font-bold px-1.5 py-0.5 rounded-md bg-pastel-blue/15 text-blue-600 dark:text-dream-neon-blue border border-pastel-blue/20 flex items-center gap-0.5"
                    >
                      <Sparkles size={8} />
                      {ench.display_name || `${ench.id} ${ench.level}`}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </button>
        )
      })}
    </div>
  )
}

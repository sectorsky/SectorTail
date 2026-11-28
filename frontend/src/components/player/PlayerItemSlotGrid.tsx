'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Grid item slot renderer for player inventory with retro pixelated icons, glint, durability bars, and selection state.
 * JA: ドット絵アイコン、エンチャント輝き、耐久値バー、および選択状態の視覚表示を備えたプレイヤースロットグリッド描画コンポーネント。
 */

import React from 'react'
import PlayerItemIcon, { type IconLoadStatus } from '@/components/player/PlayerItemIcon'
import { getDurabilityInfo } from '@/lib/itemIconRenderer'

export interface ItemEnchantment {
  id: string
  level: number
  display_name?: string
}

export interface ItemSummary {
  slot: number
  id: string
  item_id?: string
  raw_id?: string
  count: number
  display_name?: string
  name?: string | null
  custom_name?: string | null
  lore?: string[]
  enchantments?: ItemEnchantment[]
  has_glint?: boolean
  tint_color?: string | null
  damage?: number | null
  max_damage?: number | null
  icon_url?: string | null
  render_hash?: string
  icon_cached?: boolean
}

interface Props {
  items: (ItemSummary | null)[]
  columns?: number
  emptyLabel?: string
  selectedItem?: ItemSummary | null
  onSelectItem?: (item: ItemSummary) => void
  serverId?: string | number
  onIconStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
}

export default function PlayerItemSlotGrid({
  items,
  columns = 9,
  emptyLabel = '',
  selectedItem,
  onSelectItem,
  serverId,
  onIconStatusChange,
}: Props) {
  if (items.length === 0) {
    return (
      <div className="py-6 text-center text-xs text-gray-400 dark:text-gray-500">
        {emptyLabel}
      </div>
    )
  }

  return (
    <div
      className="grid gap-1.5"
      style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
    >
      {items.map((item, idx) => {
        if (!item) {
          return (
            <div
              key={`empty-${idx}`}
              className="aspect-square rounded-xl border border-dashed border-pastel-blue/30 dark:border-dream-border/50 bg-black/5 dark:bg-white/5 flex items-center justify-center"
            />
          )
        }

        const cleanId = (item.item_id || item.raw_id || item.id).replace(/^minecraft:/, '')
        const displayName = item.display_name || item.name || cleanId
        const isSelected =
          selectedItem?.slot === item.slot &&
          (selectedItem?.id === item.id || selectedItem?.item_id === item.item_id)
        const durability = getDurabilityInfo(item.damage, item.max_damage)

        return (
          <button
            key={`slot-${idx}-${item.slot ?? 'none'}`}
            type="button"
            onClick={() => onSelectItem?.(item)}
            title={`${displayName} (x${item.count}) [Slot ${item.slot}]`}
            className={`aspect-square rounded-xl border p-1 relative flex items-center justify-center transition cursor-pointer select-none group ${
              isSelected
                ? 'border-pastel-blue ring-2 ring-pastel-blue/60 bg-pastel-blue/20 dark:bg-pastel-blue/30 shadow-md scale-[1.03]'
                : 'border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface hover:border-pastel-blue hover:scale-105'
            }`}
          >
            {/* EN: Item Icon / JA: アイテムアイコン */}
            <PlayerItemIcon
              iconUrl={item.icon_url}
              displayName={displayName}
              size="sm"
              onStatusChange={onIconStatusChange}
              serverId={serverId}
              itemId={item.item_id || item.raw_id || item.id}
              renderHash={item.render_hash}
              iconCached={item.icon_cached}
              tintColor={item.tint_color}
            />

            {/* EN: Enchantment Glint Shimmer / JA: エンチャント輝きエフェクト */}
            {item.has_glint && (
              <div className="absolute inset-0 pointer-events-none rounded-xl bg-gradient-to-tr from-purple-500/25 via-pink-400/25 to-transparent animate-pulse" />
            )}

            {/* EN: Durability Bar / JA: 耐久値ミニバー */}
            {durability && (
              <div className="absolute bottom-0.5 left-1 right-1 h-1 bg-black/60 rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: `${durability.percent}%`,
                    backgroundColor: durability.colorStyle,
                  }}
                />
              </div>
            )}

            {/* EN: Stack Count Badge / JA: スタック数バッジ */}
            {item.count > 1 && (
              <span className="absolute bottom-0.5 right-1 text-[10px] font-mono font-black text-pastel-pink dark:text-pastel-pink bg-black/40 px-1 rounded-md leading-tight">
                {item.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}

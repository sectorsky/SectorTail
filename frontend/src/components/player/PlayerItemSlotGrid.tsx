'use client'

/**
 * EN: Grid item slot renderer for player inventory, hotbar, equipment, and ender chest.
 * JA: プレイヤー所持品、ホットバー、防具、エンダーチェストのアイテムスロット描画コンポーネント。
 */

import React from 'react'
import { Package } from 'lucide-react'

export interface ItemSummary {
  slot: number
  id: string
  count: number
  damage?: number
  name?: string | null
}

interface Props {
  items: (ItemSummary | null)[]
  columns?: number
  emptyLabel?: string
}

export default function PlayerItemSlotGrid({
  items,
  columns = 9,
  emptyLabel = '',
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
              key={idx}
              className="aspect-square rounded-xl border border-dashed border-pastel-blue/30 dark:border-dream-border/50 bg-black/5 dark:bg-white/5 flex items-center justify-center"
            />
          )
        }

        const cleanId = item.id.replace(/^minecraft:/, '')

        return (
          <div
            key={item.slot ?? idx}
            title={`${item.name || item.id} (x${item.count}) [Slot ${item.slot}]`}
            className="aspect-square rounded-xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface p-1 relative flex flex-col items-center justify-center hover:border-pastel-blue transition group cursor-default"
          >
            <Package size={18} className="text-pastel-blue group-hover:scale-110 transition" />
            <span className="text-[9px] font-mono text-gray-700 dark:text-gray-300 truncate max-w-full px-0.5 leading-none mt-1">
              {item.name || cleanId}
            </span>
            {item.count > 1 && (
              <span className="absolute bottom-0.5 right-1 text-[10px] font-mono font-black text-pastel-pink dark:text-pastel-pink">
                {item.count}
              </span>
            )}
          </div>
        )
      })}
    </div>
  )
}

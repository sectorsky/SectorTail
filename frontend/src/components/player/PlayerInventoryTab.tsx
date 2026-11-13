'use client'

/**
 * EN: Inventory tab view supporting toggle between slot grid and mobile item list view.
 * JA: スロットグリッド表示とスマホ向けリスト表示を切り替え可能なインベントリタブコンポーネント。
 */

import React from 'react'
import { Shield } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import PlayerItemSlotGrid, { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import PlayerItemListView from '@/components/player/PlayerItemListView'
import { type IconLoadStatus } from '@/components/player/PlayerItemIcon'

export interface InventoryStructure {
  hotbar: ItemSummary[]
  main: ItemSummary[]
  armor: {
    helmet: ItemSummary | null
    chestplate: ItemSummary | null
    leggings: ItemSummary | null
    boots: ItemSummary | null
  }
  offhand: ItemSummary | null
  extended_slots: ItemSummary[]
}

interface Props {
  inventory: InventoryStructure
  viewMode: 'grid' | 'list'
  selectedItem: ItemSummary | null
  onSelectItem: (item: ItemSummary) => void
  serverId: string | number
  onIconStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
}

export default function PlayerInventoryTab({
  inventory,
  viewMode,
  selectedItem,
  onSelectItem,
  serverId,
  onIconStatusChange,
}: Props) {
  const { t } = useI18n()

  const hotbarSlots: (ItemSummary | null)[] = Array.from({ length: 9 }, (_, i) => {
    return inventory.hotbar?.find((it) => it.slot === i) || null
  })
  const mainSlots: (ItemSummary | null)[] = Array.from({ length: 27 }, (_, i) => {
    return inventory.main?.find((it) => it.slot === i + 9) || null
  })
  const armorList: (ItemSummary | null)[] = [
    inventory.armor?.helmet || null,
    inventory.armor?.chestplate || null,
    inventory.armor?.leggings || null,
    inventory.armor?.boots || null,
    inventory.offhand || null,
  ]

  const allItems: (ItemSummary | null)[] = [
    ...armorList,
    ...mainSlots,
    ...hotbarSlots,
    ...(inventory.extended_slots || []),
  ]

  if (viewMode === 'list') {
    return (
      <PlayerItemListView
        items={allItems}
        selectedItem={selectedItem}
        onSelectItem={onSelectItem}
        onIconStatusChange={onIconStatusChange}
      />
    )
  }

  return (
    <div className="space-y-4">
      {/* EN: Armor & Offhand Grid / JA: 防具およびオフハンド */}
      <div>
        <span className="text-xs font-bold text-gray-500 dark:text-gray-400 flex items-center gap-1 mb-1.5">
          <Shield size={14} /> {t('player_detail.armor')} & {t('player_detail.offhand')}
        </span>
        <PlayerItemSlotGrid
          items={armorList}
          columns={5}
          selectedItem={selectedItem}
          onSelectItem={onSelectItem}
          serverId={serverId}
          onIconStatusChange={onIconStatusChange}
        />
      </div>

      {/* EN: Main 27-slot Inventory / JA: メイン27スロットインベントリ */}
      <div>
        <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
          {t('player_detail.main_inventory')}
        </span>
        <PlayerItemSlotGrid
          items={mainSlots}
          columns={9}
          selectedItem={selectedItem}
          onSelectItem={onSelectItem}
          serverId={serverId}
          onIconStatusChange={onIconStatusChange}
        />
      </div>

      {/* EN: Hotbar 9-slot Grid / JA: ホットバー9スロット */}
      <div>
        <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
          {t('player_detail.hotbar')}
        </span>
        <PlayerItemSlotGrid
          items={hotbarSlots}
          columns={9}
          selectedItem={selectedItem}
          onSelectItem={onSelectItem}
          serverId={serverId}
          onIconStatusChange={onIconStatusChange}
        />
      </div>

      {/* EN: Dynamic Mod / Extended Slots / JA: Mod拡張スロット */}
      {inventory.extended_slots && inventory.extended_slots.length > 0 && (
        <div>
          <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
            {t('player_detail.extended_slots')}
          </span>
          <PlayerItemSlotGrid
            items={inventory.extended_slots}
            columns={9}
            selectedItem={selectedItem}
            onSelectItem={onSelectItem}
            serverId={serverId}
            onIconStatusChange={onIconStatusChange}
          />
        </div>
      )}
    </div>
  )
}

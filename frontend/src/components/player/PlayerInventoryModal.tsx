'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Player detailed inspection modal showing live/offline vitals, responsive inventory, ender chest, and stats.
 * JA: プレイヤーのバイタル、レスポンシブなインベントリ表示（グリッド/リスト切替）、詳細インスペクター、統計を表示するモーダル。
 */

import { useState } from 'react'
import { LayoutGrid, List } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import PlayerIconLoadingBanner from '@/components/player/PlayerIconLoadingBanner'
import PlayerInventoryTab from '@/components/player/PlayerInventoryTab'
import PlayerItemInspector from '@/components/player/PlayerItemInspector'
import PlayerItemListView from '@/components/player/PlayerItemListView'
import PlayerItemSlotGrid from '@/components/player/PlayerItemSlotGrid'
import PlayerStatsGrid from '@/components/player/PlayerStatsGrid'
import PlayerVitalsBar from '@/components/player/PlayerVitalsBar'
import Dialog from '@/components/ui/Dialog'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { buildEnderChestSlots, useInventoryIconProgress } from '@/hooks/useInventoryIconProgress'
import { usePlayerInventoryDetail } from '@/hooks/usePlayerInventoryDetail'

interface Props {
  onClose: () => void
  serverId: string
  playerIdentifier: string
}

type ModalTab = 'inventory' | 'ender_chest' | 'stats'
type ViewMode = 'grid' | 'list'

export default function PlayerInventoryModal({ onClose, serverId, playerIdentifier }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<ModalTab>('inventory')
  const [viewMode, setViewMode] = useState<ViewMode>('grid')
  const { detail, loading, selectedItem, setSelectedItem } = usePlayerInventoryDetail({ isOpen: true, serverId, playerIdentifier })
  const icons = useInventoryIconProgress({ isOpen: true, loading, detail, tab, viewMode, selectedItem })
  const itemProps = { selectedItem, onSelectItem: setSelectedItem, serverId, onIconStatusChange: icons.handleIconStatusChange }
  const EnderView = viewMode === 'grid' ? PlayerItemSlotGrid : PlayerItemListView

  return (
    <Dialog
      open
      onClose={onClose}
      size="lg"
      title={detail?.name || playerIdentifier}
      description={(
        <>
          {!loading && <span className="font-bold">{t(detail?.is_online ? 'player_detail.online' : 'player_detail.offline')}</span>}
          <span className="block break-all font-mono text-xs">{detail?.uuid || t('player_detail.offline_unknown_uuid')}</span>
        </>
      )}
    >
      {loading ? (
        <LoadingSpinner size="md" className="py-10" message={t('player_detail.loading_inventory')} />
      ) : !detail ? (
        <p className="py-10 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('player_detail.offline_data_missing')}</p>
      ) : (
        <div className="space-y-4">
          <PlayerVitalsBar health={detail.health} foodLevel={detail.food_level} xpLevel={detail.xp_level} pos={detail.pos} dimension={detail.dimension} />
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <SegmentedTabs
              size="small"
              label={t('player_detail.inspect_btn')}
              value={tab}
              onChange={setTab}
              options={[
                { key: 'inventory', label: t('player_detail.tab_inventory') },
                { key: 'ender_chest', label: t('player_detail.tab_ender_chest') },
                { key: 'stats', label: t('player_detail.tab_stats') },
              ]}
              className="w-full sm:w-auto"
            />
            {tab !== 'stats' && (
              <SegmentedTabs
                size="small"
                label={t('player_detail.view_mode')}
                value={viewMode}
                onChange={setViewMode}
                options={[
                  { key: 'grid', label: t('player_detail.view_mode_grid'), icon: LayoutGrid },
                  { key: 'list', label: t('player_detail.view_mode_list'), icon: List },
                ]}
              />
            )}
          </div>
          {tab === 'stats' ? (
            <PlayerStatsGrid stats={detail.stats} />
          ) : (
            <>
              <PlayerIconLoadingBanner visible={icons.showBanner} doneCount={icons.settledIcons} totalCount={icons.totalIcons} />
              <PlayerItemInspector item={selectedItem} serverId={serverId} onIconStatusChange={icons.handleIconStatusChange} />
              {tab === 'inventory'
                ? <PlayerInventoryTab inventory={detail.inventory} viewMode={viewMode} {...itemProps} />
                : <EnderView items={buildEnderChestSlots(detail.ender_chest)} emptyLabel={t('player_detail.empty_ender_chest')} {...itemProps} />}
            </>
          )}
        </div>
      )}
    </Dialog>
  )
}

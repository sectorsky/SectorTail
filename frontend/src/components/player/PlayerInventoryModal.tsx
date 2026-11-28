'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Player detailed inspection modal showing live/offline vitals, responsive inventory, ender chest, and stats.
 * JA: プレイヤーのバイタル、レスポンシブなインベントリ表示（グリッド/リスト切替）、詳細インスペクター、統計を表示するモーダル。
 */

import React, { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  X,
  Backpack,
  Box,
  BarChart3,
  LayoutGrid,
  List,
} from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import PlayerItemSlotGrid from '@/components/player/PlayerItemSlotGrid'
import PlayerItemListView from '@/components/player/PlayerItemListView'
import PlayerItemInspector from '@/components/player/PlayerItemInspector'
import PlayerInventoryTab from '@/components/player/PlayerInventoryTab'
import PlayerIconLoadingBanner from '@/components/player/PlayerIconLoadingBanner'
import PlayerStatsGrid from '@/components/player/PlayerStatsGrid'
import PlayerVitalsBar from '@/components/player/PlayerVitalsBar'
import LoadingSpinner from '@/components/LoadingSpinner'
import {
  buildEnderChestSlots,
  useInventoryIconProgress,
} from '@/hooks/useInventoryIconProgress'
import { usePlayerInventoryDetail } from '@/hooks/usePlayerInventoryDetail'

interface Props {
  isOpen: boolean
  onClose: () => void
  serverId: string | number
  playerIdentifier: string
}

type ModalTab = 'inventory' | 'ender_chest' | 'stats'
type ViewMode = 'grid' | 'list'

export default function PlayerInventoryModal({
  isOpen,
  onClose,
  serverId,
  playerIdentifier,
}: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<ModalTab>('inventory')
  const [viewMode, setViewMode] = useState<ViewMode>('grid')
  const { detail, loading, selectedItem, setSelectedItem } = usePlayerInventoryDetail({
    isOpen,
    serverId,
    playerIdentifier,
  })
  const {
    handleIconStatusChange,
    totalIcons,
    settledIcons,
    showBanner,
  } = useInventoryIconProgress({
    isOpen,
    loading,
    detail,
    tab,
    viewMode,
    selectedItem,
  })

  if (!isOpen) return null

  const enderSlots = buildEnderChestSlots(detail?.ender_chest)

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          transition={{ type: 'spring', damping: 26, stiffness: 310 }}
          className="card-puffy max-w-2xl w-full p-6 space-y-4 relative bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 shadow-xl max-h-[90vh] overflow-y-auto"
        >
          <button
            type="button"
            onClick={onClose}
            className="absolute top-4 right-4 p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 hover:text-gray-600 dark:hover:text-white"
          >
            <X size={18} />
          </button>

          {/* EN: Player Header / JA: プレイヤー基本情報ヘッダー */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-pastel-blue/20 flex items-center justify-center font-black text-pastel-blue text-lg">
              {detail?.name?.[0]?.toUpperCase() || 'P'}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-lg font-black text-gray-800 dark:text-white">
                  {detail?.name || playerIdentifier}
                </h3>
                <span
                  className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                    detail?.is_online
                      ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border border-emerald-500/30'
                      : 'bg-gray-200 dark:bg-gray-700 text-gray-600 dark:text-gray-300'
                  }`}
                >
                  {detail?.is_online ? t('player_detail.online') : t('player_detail.offline')}
                </span>
              </div>
              <p className="text-[11px] font-mono text-gray-400 dark:text-gray-500">
                {detail?.uuid || t('player_detail.offline_unknown_uuid')}
              </p>
            </div>
          </div>

          {loading ? (
            <LoadingSpinner
              size="md"
              className="py-10"
              message={t('player_detail.loading_inventory')}
            />
          ) : detail ? (
            <>
              <PlayerVitalsBar
                health={detail.health}
                foodLevel={detail.food_level}
                xpLevel={detail.xp_level}
                pos={detail.pos}
                dimension={detail.dimension}
              />

              {/* EN: Tab Navigation & View Mode Toggle / JA: タブナビゲーションおよび表示切替 */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-pastel-blue/20 dark:border-dream-border/50 pb-2.5">
                <div className="flex gap-2">
                  {(
                    [
                      { id: 'inventory', label: t('player_detail.tab_inventory'), icon: Backpack },
                      { id: 'ender_chest', label: t('player_detail.tab_ender_chest'), icon: Box },
                      { id: 'stats', label: t('player_detail.tab_stats'), icon: BarChart3 },
                    ] as const
                  ).map((tItem) => {
                    const Icon = tItem.icon
                    const active = tab === tItem.id
                    return (
                      <button
                        key={tItem.id}
                        type="button"
                        onClick={() => setTab(tItem.id)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center gap-1.5 ${
                          active
                            ? 'bg-pastel-blue text-white shadow-sm'
                            : 'bg-pastel-blue/10 dark:bg-dream-surface text-gray-700 dark:text-gray-300 hover:bg-pastel-blue/20'
                        }`}
                      >
                        <Icon size={14} />
                        {tItem.label}
                      </button>
                    )
                  })}
                </div>

                {tab !== 'stats' && (
                  <div className="flex items-center gap-1 bg-pastel-blue/10 dark:bg-dream-surface/60 p-1 rounded-xl">
                    <button
                      type="button"
                      onClick={() => setViewMode('grid')}
                      title={t('player_detail.view_mode_grid')}
                      className={`px-2 py-1 rounded-lg text-xs font-bold transition flex items-center gap-1 ${
                        viewMode === 'grid'
                          ? 'bg-pastel-blue text-white shadow-sm'
                          : 'text-gray-600 dark:text-gray-300 hover:text-pastel-blue'
                      }`}
                    >
                      <LayoutGrid size={13} />
                      <span className="hidden sm:inline">{t('player_detail.view_mode_grid')}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setViewMode('list')}
                      title={t('player_detail.view_mode_list')}
                      className={`px-2 py-1 rounded-lg text-xs font-bold transition flex items-center gap-1 ${
                        viewMode === 'list'
                          ? 'bg-pastel-blue text-white shadow-sm'
                          : 'text-gray-600 dark:text-gray-300 hover:text-pastel-blue'
                      }`}
                    >
                      <List size={13} />
                      <span className="hidden sm:inline">{t('player_detail.view_mode_list')}</span>
                    </button>
                  </div>
                )}
              </div>

              {/* EN: Item Icon Generation Progress Banner / JA: アイコン生成進捗バナー */}
              {tab !== 'stats' && (
                <PlayerIconLoadingBanner
                  visible={showBanner}
                  doneCount={settledIcons}
                  totalCount={totalIcons}
                />
              )}

              {/* EN: Item Inspector Panel / JA: アイテム詳細インスペクター */}
              {tab !== 'stats' && (
                <PlayerItemInspector
                  item={selectedItem}
                  serverId={serverId}
                  onIconStatusChange={handleIconStatusChange}
                />
              )}

              {/* EN: Tab Content Views / JA: タブコンテンツ表示 */}
              {tab === 'inventory' ? (
                <PlayerInventoryTab
                  inventory={detail.inventory}
                  viewMode={viewMode}
                  selectedItem={selectedItem}
                  onSelectItem={setSelectedItem}
                  serverId={serverId}
                  onIconStatusChange={handleIconStatusChange}
                />
              ) : tab === 'ender_chest' ? (
                viewMode === 'grid' ? (
                  <PlayerItemSlotGrid
                    items={enderSlots}
                    columns={9}
                    emptyLabel={t('player_detail.empty_ender_chest')}
                    selectedItem={selectedItem}
                    onSelectItem={setSelectedItem}
                    serverId={serverId}
                    onIconStatusChange={handleIconStatusChange}
                  />
                ) : (
                  <PlayerItemListView
                    items={enderSlots}
                    selectedItem={selectedItem}
                    onSelectItem={setSelectedItem}
                    emptyLabel={t('player_detail.empty_ender_chest')}
                    serverId={serverId}
                    onIconStatusChange={handleIconStatusChange}
                  />
                )
              ) : (
                <PlayerStatsGrid stats={detail.stats} />
              )}
            </>
          ) : (
            <p className="py-6 text-center text-xs text-gray-400">
              {t('player_detail.offline_data_missing')}
            </p>
          )}

          <div className="flex justify-end pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-surface transition"
            >
              {t('player_detail.close')}
            </button>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}

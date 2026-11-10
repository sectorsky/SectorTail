'use client'

/**
 * EN: Player detailed inspection modal showing live/offline vitals, inventory grid, ender chest, and stats.
 * JA: オンライン/オフラインプレイヤーの詳細ステータス、インベントリ、エンダーチェスト、統計を表示するモーダル。
 */

import React, { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  X, Shield, Backpack, Box, BarChart3,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { playerApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import PlayerItemSlotGrid, { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import PlayerVitalsBar from '@/components/player/PlayerVitalsBar'

interface PlayerDetailData {
  uuid: string
  name: string
  is_online: boolean
  health: number
  food_level: number
  xp_level: number
  xp_progress: number
  score: number
  dimension: string
  pos: [number, number, number]
  inventory: {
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
  ender_chest: ItemSummary[]
  stats: Record<string, number>
}

interface Props {
  isOpen: boolean
  onClose: () => void
  serverId: string | number
  playerIdentifier: string
}

type ModalTab = 'inventory' | 'ender_chest' | 'stats'

export default function PlayerInventoryModal({
  isOpen,
  onClose,
  serverId,
  playerIdentifier,
}: Props) {
  const { t } = useI18n()
  const [detail, setDetail] = useState<PlayerDetailData | null>(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState<ModalTab>('inventory')

  const loadDetail = useCallback(async () => {
    if (!playerIdentifier) return
    setLoading(true)
    try {
      const res = await playerApi.detail(serverId, playerIdentifier)
      setDetail(res.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error')))
    } finally {
      setLoading(false)
    }
  }, [serverId, playerIdentifier, t])

  useEffect(() => {
    if (isOpen) void loadDetail()
  }, [isOpen, loadDetail])

  if (!isOpen) return null

  // EN: Build fixed length slot arrays for vanilla 9-slot hotbar and 27-slot main inventory.
  // JA: バニラの9スロットホットバーおよび27スロットメインインベントリ用に固定長配列を生成。
  const hotbarSlots: (ItemSummary | null)[] = Array.from({ length: 9 }, (_, i) => {
    return detail?.inventory?.hotbar?.find((it) => it.slot === i) || null
  })
  const mainSlots: (ItemSummary | null)[] = Array.from({ length: 27 }, (_, i) => {
    return detail?.inventory?.main?.find((it) => it.slot === i + 9) || null
  })
  const enderSlots: (ItemSummary | null)[] = Array.from({ length: 27 }, (_, i) => {
    return detail?.ender_chest?.find((it) => it.slot === i) || null
  })

  const armorList: (ItemSummary | null)[] = [
    detail?.inventory?.armor?.helmet || null,
    detail?.inventory?.armor?.chestplate || null,
    detail?.inventory?.armor?.leggings || null,
    detail?.inventory?.armor?.boots || null,
    detail?.inventory?.offhand || null,
  ]

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          transition={{ type: 'spring', damping: 26, stiffness: 310 }}
          className="card-puffy max-w-2xl w-full p-6 space-y-5 relative bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 shadow-xl max-h-[90vh] overflow-y-auto"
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
                {detail?.uuid || 'Offline / Unknown UUID'}
              </p>
            </div>
          </div>

          {loading ? (
            <div className="py-12 text-center text-sm text-gray-500 dark:text-gray-400">
              {t('common.loading')}
            </div>
          ) : detail ? (
            <>
              <PlayerVitalsBar
                health={detail.health}
                foodLevel={detail.food_level}
                xpLevel={detail.xp_level}
                pos={detail.pos}
              />

              {/* EN: Tab Navigation / JA: タブナビゲーション */}
              <div className="flex gap-2 border-b border-pastel-blue/20 dark:border-dream-border/50 pb-2.5">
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

              {tab === 'inventory' ? (
                <div className="space-y-4">
                  <div>
                    <span className="text-xs font-bold text-gray-500 dark:text-gray-400 flex items-center gap-1 mb-1.5">
                      <Shield size={14} /> {t('player_detail.armor')} & {t('player_detail.offhand')}
                    </span>
                    <PlayerItemSlotGrid items={armorList} columns={5} />
                  </div>

                  <div>
                    <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
                      {t('player_detail.main_inventory')}
                    </span>
                    <PlayerItemSlotGrid items={mainSlots} columns={9} />
                  </div>

                  <div>
                    <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
                      {t('player_detail.hotbar')}
                    </span>
                    <PlayerItemSlotGrid items={hotbarSlots} columns={9} />
                  </div>

                  {detail.inventory.extended_slots.length > 0 && (
                    <div>
                      <span className="text-xs font-bold text-gray-500 dark:text-gray-400 block mb-1.5">
                        {t('player_detail.extended_slots')}
                      </span>
                      <PlayerItemSlotGrid items={detail.inventory.extended_slots} columns={9} />
                    </div>
                  )}
                </div>
              ) : tab === 'ender_chest' ? (
                <div className="space-y-2">
                  <PlayerItemSlotGrid
                    items={enderSlots}
                    columns={9}
                    emptyLabel={t('player_detail.empty_ender_chest')}
                  />
                </div>
              ) : (
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.play_time')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {t('player_detail.play_time_hours', {
                        hours: Math.floor((detail.stats.play_time_minutes || 0) / 60),
                        minutes: (detail.stats.play_time_minutes || 0) % 60,
                      })}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.deaths')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {detail.stats.deaths ?? 0}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.mob_kills')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {detail.stats.mob_kills ?? 0}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.player_kills')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {detail.stats.player_kills ?? 0}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.damage_dealt')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {detail.stats.damage_dealt ?? 0}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5">
                    <span className="text-[11px] text-gray-400 block">{t('player_detail.damage_taken')}</span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white">
                      {detail.stats.damage_taken ?? 0}
                    </span>
                  </div>
                </div>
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

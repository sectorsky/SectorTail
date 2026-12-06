'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook fetching player detail payload and initializing default inspector selection.
 * JA: プレイヤー詳細データの取得および初期選択アイテムの設定を管理するカスタムフック。
 */

import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { playerApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import { type InventoryStructure } from '@/components/player/PlayerInventoryTab'

/**
 * EN: Complete serialized player vitals, inventory sections, ender chest, and stats response.
 * JA: API から返却されるプレイヤーバイタル、インベントリ各領域、エンダーチェスト、統計のレスポンス型。
 */
export interface PlayerDetailData {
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
  inventory: InventoryStructure
  ender_chest: ItemSummary[]
  stats: Record<string, number>
}

interface Params {
  isOpen: boolean
  serverId: string | number
  playerIdentifier: string
}

/**
 * EN: Load player details when modal opens and select first non-empty inventory item automatically.
 * JA: モーダル展開時にプレイヤー詳細を取得し、最初の所持アイテムを自動的に選択状態にする。
 */
export function usePlayerInventoryDetail({
  isOpen,
  serverId,
  playerIdentifier,
}: Params) {
  const { t, lang } = useI18n()
  const [detail, setDetail] = useState<PlayerDetailData | null>(null)
  const [loading, setLoading] = useState(true)
  const [selectedItem, setSelectedItem] = useState<ItemSummary | null>(null)
  const tRef = useRef(t)
  const requestIdRef = useRef(0)

  useEffect(() => {
    tRef.current = t
  }, [t])

  useEffect(() => {
    if (!isOpen || !playerIdentifier) {
      setDetail(null)
      setSelectedItem(null)
      setLoading(false)
      return
    }

    // EN: Abort superseded detail requests cleanly so StrictMode remounts or rapid player switches never overwrite state.
    // JA: 重複・旧世代のプレイヤー詳細リクエストを AbortController で中断し、StrictMode 再マウントや高速切替時の状態上書きを防止する。
    const requestId = ++requestIdRef.current
    const controller = new AbortController()
    setDetail(null)
    setSelectedItem(null)
    setLoading(true)

    void (async () => {
      try {
        const res = await playerApi.detail(
          serverId,
          playerIdentifier,
          lang,
          controller.signal,
        )
        if (controller.signal.aborted || requestIdRef.current !== requestId) return
        setDetail(res.data)
      } catch (err: unknown) {
        const errObj = err as { code?: string; name?: string } | null
        const canceled =
          controller.signal.aborted ||
          axios.isCancel(err) ||
          errObj?.code === 'ERR_CANCELED' ||
          errObj?.name === 'AbortError'
        if (canceled || requestIdRef.current !== requestId) return
        toast.error(extractErrorMessage(err, tRef.current('common.error'), tRef.current))
      } finally {
        if (!controller.signal.aborted && requestIdRef.current === requestId) {
          setLoading(false)
        }
      }
    })()

    return () => {
      controller.abort()
    }
  }, [isOpen, serverId, playerIdentifier, lang])

  // EN: Auto-select first item for inspector panel when inventory data loads.
  // JA: インベントリ読み込み完了時に最初のアイテムを自動選択。
  useEffect(() => {
    if (detail) {
      const firstItem =
        detail.inventory.hotbar.find(Boolean) ||
        detail.inventory.main.find(Boolean) ||
        detail.inventory.armor.helmet ||
        detail.inventory.armor.chestplate ||
        detail.inventory.armor.leggings ||
        detail.inventory.armor.boots ||
        detail.inventory.offhand ||
        detail.inventory.extended_slots?.find(Boolean) ||
        detail.ender_chest.find(Boolean) ||
        null
      setSelectedItem(firstItem)
    }
  }, [detail])

  return {
    detail,
    loading,
    selectedItem,
    setSelectedItem,
  }
}

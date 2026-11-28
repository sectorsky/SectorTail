'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook tracking unique item icon loading progress across inventory and ender chest tabs.
 * JA: インベントリおよびエンダーチェストタブで表示中のユニークアイコン読み込み進捗を追跡するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import { type IconLoadStatus } from '@/components/player/PlayerItemIcon'

interface InventorySlice {
  hotbar?: ItemSummary[]
  main?: ItemSummary[]
  armor?: {
    helmet?: ItemSummary | null
    chestplate?: ItemSummary | null
    leggings?: ItemSummary | null
    boots?: ItemSummary | null
  }
  offhand?: ItemSummary | null
  extended_slots?: ItemSummary[]
}

interface DetailSlice {
  inventory?: InventorySlice
  ender_chest?: ItemSummary[]
}

interface Params {
  isOpen: boolean
  loading: boolean
  detail: DetailSlice | null
  tab: 'inventory' | 'ender_chest' | 'stats'
  viewMode: 'grid' | 'list'
  selectedItem: ItemSummary | null
}

/**
 * EN: Normalized slot arrays shared between inventory views and icon progress tracking for 1:1 parity.
 * JA: インベントリ表示とアイコン進捗集計で 1:1 の整合性を保つための正規化スロット配列群。
 */
export interface InventorySlotSlices {
  hotbarSlots: (ItemSummary | null)[]
  mainSlots: (ItemSummary | null)[]
  armorList: (ItemSummary | null)[]
  extendedSlots: ItemSummary[]
  allGridItems: (ItemSummary | null)[]
}

/**
 * EN: Build canonical hotbar, main, armor/offhand, and extended slot arrays matching grid and list rendering.
 * JA: グリッド・リスト描画と同一のスロットインデックス基準でホットバー・メイン・防具・拡張スロットを構築する。
 */
export function buildInventorySlotSlices(
  inventory: InventorySlice | null | undefined,
): InventorySlotSlices {
  const hotbarSlots: (ItemSummary | null)[] = Array.from({ length: 9 }, (_, i) => {
    return inventory?.hotbar?.find((it) => it.slot === i) || null
  })
  const mainSlots: (ItemSummary | null)[] = Array.from({ length: 27 }, (_, i) => {
    return inventory?.main?.find((it) => it.slot === i + 9) || null
  })
  const armorList: (ItemSummary | null)[] = [
    inventory?.armor?.helmet || null,
    inventory?.armor?.chestplate || null,
    inventory?.armor?.leggings || null,
    inventory?.armor?.boots || null,
    inventory?.offhand || null,
  ]
  const extendedSlots = inventory?.extended_slots || []
  const allGridItems: (ItemSummary | null)[] = [
    ...armorList,
    ...mainSlots,
    ...hotbarSlots,
    ...extendedSlots,
  ]
  return {
    hotbarSlots,
    mainSlots,
    armorList,
    extendedSlots,
    allGridItems,
  }
}

/**
 * EN: Build canonical 27-slot ender chest grid array matching rendered slot indices.
 * JA: エンダーチェスト描画スロット番号（0〜26）と一致する 27 スロット配列を構築する。
 */
export function buildEnderChestSlots(
  enderChest: ItemSummary[] | null | undefined,
): (ItemSummary | null)[] {
  return Array.from({ length: 27 }, (_, i) => {
    return enderChest?.find((it) => it.slot === i) || null
  })
}

/**
 * EN: Delay in ms before showing the generation banner so fast uncached synthesis finishes without layout jump.
 * JA: 短時間で完了する未キャッシュ生成時に進捗バナーが一瞬点滅してレイアウトが揺れるのを防ぐ表示遅延ミリ秒。
 */
const BANNER_SHOW_DELAY_MS = 250

/**
 * EN: Aggregates per-icon load callbacks for uncached server icons into settled/total counts and banner visibility.
 * JA: 未生成アイテムアイコンの読み込み状態コールバックを集計し、完了数・総数および進捗バナー表示状態を算出する。
 */
export function useInventoryIconProgress({
  isOpen,
  loading,
  detail,
  tab,
  viewMode,
  selectedItem,
}: Params) {
  const [statusState, setStatusState] = useState<{
    key: DetailSlice | null
    statuses: Record<string, IconLoadStatus>
  }>({ key: null, statuses: {} })
  const [showBanner, setShowBanner] = useState(false)

  const uncachedUrls = useMemo(() => {
    if (!detail || tab === 'stats') return []
    const urlCacheMap = new Map<string, boolean>()

    const collect = (
      item: ItemSummary | null | undefined,
      requirePositiveCount: boolean,
    ) => {
      if (!item?.icon_url) return
      if (requirePositiveCount && item.count <= 0) return
      // EN: Keep URL tracked for progress banner when server disk cache has not yet generated the icon.
      // JA: サーバー側ディスクキャッシュが未生成のアイコンのみ進捗バナー監視対象として記録する。
      const prevCached = urlCacheMap.get(item.icon_url)
      const isCached = item.icon_cached === true
      urlCacheMap.set(
        item.icon_url,
        prevCached === undefined ? isCached : prevCached && isCached,
      )
    }

    const requirePositive = viewMode === 'list'
    if (tab === 'inventory') {
      const { allGridItems } = buildInventorySlotSlices(detail.inventory)
      allGridItems.forEach((it) => collect(it, requirePositive))
    } else if (tab === 'ender_chest') {
      buildEnderChestSlots(detail.ender_chest).forEach((it) =>
        collect(it, requirePositive),
      )
    }

    // EN: Inspector always mounts selectedItem regardless of list count filter.
    // JA: インスペクターはリスト個数フィルタに関わらず選択中アイテムを常に描画するため集計対象に含める。
    collect(selectedItem, false)

    const urls: string[] = []
    urlCacheMap.forEach((cached, url) => {
      if (!cached) urls.push(url)
    })
    return urls
  }, [detail, tab, viewMode, selectedItem])

  // EN: Ignore status records belonging to previous detail payloads so stale progress cannot leak across reloads.
  // JA: 再読み込み時の古い進捗状態が混入しないよう、現在の detail 参照と一致する記録のみを有効化する。
  const effectiveStatuses = useMemo(
    () => (statusState.key === detail ? statusState.statuses : {}),
    [statusState, detail],
  )

  const handleIconStatusChange = useCallback(
    (iconUrl: string, status: IconLoadStatus) => {
      setStatusState((prev) => {
        const base = prev.key === detail ? prev.statuses : {}
        if (base[iconUrl] === status) {
          return prev.key === detail ? prev : { key: detail, statuses: base }
        }
        return {
          key: detail,
          statuses: { ...base, [iconUrl]: status },
        }
      })
    },
    [detail],
  )

  const totalIcons = uncachedUrls.length
  const settledIcons = useMemo(() => {
    let done = 0
    for (const url of uncachedUrls) {
      const s = effectiveStatuses[url]
      if (s === 'loaded' || s === 'error') {
        done += 1
      }
    }
    return done
  }, [uncachedUrls, effectiveStatuses])

  const pendingIcons = Math.max(0, totalIcons - settledIcons)
  const hasPendingUncached = pendingIcons > 0

  useEffect(() => {
    if (!isOpen || loading || !detail || tab === 'stats' || !hasPendingUncached) {
      setShowBanner(false)
      return
    }
    const timer = setTimeout(() => {
      setShowBanner(true)
    }, BANNER_SHOW_DELAY_MS)
    return () => clearTimeout(timer)
  }, [isOpen, loading, detail, tab, hasPendingUncached])

  return {
    handleIconStatusChange,
    totalIcons,
    settledIcons,
    pendingIcons,
    showBanner,
  }
}

'use client'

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
  selectedItem: ItemSummary | null
}

/**
 * EN: Delay in ms before displaying the progress banner so cached opens render without flicker.
 * JA: キャッシュ済みアイコンの即時読み込み時に進捗バナーが一瞬ちらつくのを防ぐ表示遅延ミリ秒。
 */
const BANNER_SHOW_DELAY_MS = 150

/**
 * EN: Aggregates per-icon load callbacks into settled/total counts and debounced banner visibility.
 * JA: 各アイコンからの読み込み状態コールバックを集計し、完了数・総数およびちらつき防止付き表示状態を算出する。
 */
export function useInventoryIconProgress({
  isOpen,
  loading,
  detail,
  tab,
  selectedItem,
}: Params) {
  const [statusState, setStatusState] = useState<{
    key: DetailSlice | null
    statuses: Record<string, IconLoadStatus>
  }>({ key: null, statuses: {} })
  const [showBanner, setShowBanner] = useState(false)

  const requiredUrls = useMemo(() => {
    if (!detail || tab === 'stats') return []
    const urls = new Set<string>()

    const collect = (item: ItemSummary | null | undefined) => {
      if (item?.icon_url) urls.add(item.icon_url)
    }

    if (tab === 'inventory' && detail.inventory) {
      detail.inventory.hotbar?.forEach(collect)
      detail.inventory.main?.forEach(collect)
      detail.inventory.extended_slots?.forEach(collect)
      collect(detail.inventory.armor?.helmet)
      collect(detail.inventory.armor?.chestplate)
      collect(detail.inventory.armor?.leggings)
      collect(detail.inventory.armor?.boots)
      collect(detail.inventory.offhand)
    } else if (tab === 'ender_chest' && detail.ender_chest) {
      detail.ender_chest.forEach(collect)
    }

    collect(selectedItem)
    return Array.from(urls)
  }, [detail, tab, selectedItem])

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

  const totalIcons = requiredUrls.length
  const settledIcons = useMemo(() => {
    let done = 0
    for (const url of requiredUrls) {
      const s = effectiveStatuses[url]
      if (s === 'loaded' || s === 'error') {
        done += 1
      }
    }
    return done
  }, [requiredUrls, effectiveStatuses])

  const pendingIcons = Math.max(0, totalIcons - settledIcons)

  useEffect(() => {
    if (!isOpen || loading || !detail || tab === 'stats' || pendingIcons === 0) {
      setShowBanner(false)
      return
    }
    const timer = setTimeout(() => {
      setShowBanner(true)
    }, BANNER_SHOW_DELAY_MS)
    return () => clearTimeout(timer)
  }, [isOpen, loading, detail, tab, pendingIcons])

  return {
    handleIconStatusChange,
    totalIcons,
    settledIcons,
    pendingIcons,
    showBanner,
  }
}

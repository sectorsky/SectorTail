'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared Minecraft item icon renderer displaying a Yumekawa three-dot placeholder while loading or generating.
 * JA: アイコン生成・読み込み中に 3 点ドットのローディング表示を行い、取得完了後にドット絵アイコンへ切り替える共通コンポーネント。
 */

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { isLowSpecDevice, requestClientRenderedIcon } from '@/lib/itemIconRenderer'

/**
 * EN: Lifecycle status of an item icon image request.
 * JA: アイテムアイコン画像の読み込み状態。
 */
export type IconLoadStatus = 'loading' | 'loaded' | 'error'

/**
 * EN: Size variant matching grid slots ('sm'), list thumbnails ('md'), and inspector previews ('lg').
 * JA: グリッドスロット ('sm')、リストサムネイル ('md')、インスペクター拡大表示 ('lg') のサイズバリエーション。
 */
export type ItemIconSize = 'sm' | 'md' | 'lg'

interface Props {
  /**
   * EN: Backend endpoint URL for the synthesized item icon PNG.
   * JA: バックエンドの合成済みアイテムアイコン PNG エンドポイント URL。
   */
  iconUrl?: string | null
  /**
   * EN: Localized item name used for alt attributes and initial-letter fallback.
   * JA: alt 属性およびフォールバック頭文字表示に使用するローカライズ済みアイテム名。
   */
  displayName: string
  /**
   * EN: Visual size preset controlling fallback typography and loading dot dimensions.
   * JA: フォールバック文字サイズおよびローディングドット寸法を制御するサイズプリセット。
   */
  size?: ItemIconSize
  /**
   * EN: Optional callback invoked when this icon transitions to 'loaded' or 'error'.
   * JA: アイコン読み込みが完了 ('loaded') または失敗 ('error') した際に呼び出される任意のコールバック。
   */
  onStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
  /** EN: Server ID for client-side Write-Back rendering. / JA: クライアント Write-Back 描画対象のサーバー ID。 */
  serverId?: string | number
  /** EN: Canonical namespaced item ID (e.g. minecraft:grass_block). / JA: 名前空間付きアイテム識別子。 */
  itemId?: string | null
  /** EN: Deterministic render state hash. / JA: 描画状態を一意識別するハッシュ値。 */
  renderHash?: string
  /** EN: Whether the icon PNG already exists in server cache. / JA: サーバーキャッシュにアイコンが存在するかどうか。 */
  iconCached?: boolean
  /** EN: Optional item tint color override. / JA: アイテムに適用される染色色コード。 */
  tintColor?: string | null
}

const FALLBACK_TEXT_CLASSES: Record<ItemIconSize, string> = {
  sm: 'text-xs',
  md: 'text-base',
  lg: 'text-xl',
}

const DOT_SIZE_CLASSES: Record<ItemIconSize, { dot: string; gap: string }> = {
  sm: { dot: 'w-1.5 h-1.5', gap: 'gap-0.5' },
  md: { dot: 'w-1.5 h-1.5', gap: 'gap-1' },
  lg: { dot: 'w-2 h-2', gap: 'gap-1.5' },
}

interface InnerImageProps {
  iconUrl: string
  displayName: string
  size: ItemIconSize
  onStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
  serverId?: string | number
  itemId?: string | null
  renderHash?: string
  iconCached?: boolean
  tintColor?: string | null
}

const UNREPORTED_HANDLER = Symbol('unreported')

/**
 * EN: Inner image loader keyed by iconUrl so state resets cleanly whenever the target item changes.
 * JA: iconUrl をキーとして独立マウントし、対象アイテム切替時に読み込み状態を確実に初期化する内部画像ローダー。
 */
function ItemIconImageLoader({
  iconUrl,
  displayName,
  size,
  onStatusChange,
  serverId,
  itemId,
  renderHash,
  iconCached,
  tintColor,
}: InnerImageProps) {
  const { t } = useI18n()
  const [status, setStatus] = useState<IconLoadStatus>('loading')
  const [clientDataUrl, setClientDataUrl] = useState<string | null>(null)
  const imgRef = useRef<HTMLImageElement | null>(null)
  const settledStatusRef = useRef<'loaded' | 'error' | null>(null)
  const onStatusChangeRef = useRef(onStatusChange)
  const lastReportedHandlerRef = useRef<
    ((iconUrl: string, status: IconLoadStatus) => void) | undefined | typeof UNREPORTED_HANDLER
  >(UNREPORTED_HANDLER)

  // EN: Keep latest status callback active and re-sync already settled states whenever the handler identity refreshes.
  // JA: 最新の通知コールバックを保持しつつ、ハンドラ参照が更新された場合も確定済みのアイコン状態を即座に再同期する。
  useEffect(() => {
    onStatusChangeRef.current = onStatusChange
    if (
      settledStatusRef.current !== null &&
      lastReportedHandlerRef.current !== onStatusChange
    ) {
      lastReportedHandlerRef.current = onStatusChange
      onStatusChange?.(iconUrl, settledStatusRef.current)
    }
  }, [iconUrl, onStatusChange])

  const notifyOnce = useCallback(
    (nextStatus: 'loaded' | 'error') => {
      if (
        settledStatusRef.current === nextStatus &&
        lastReportedHandlerRef.current === onStatusChangeRef.current
      ) {
        return
      }
      settledStatusRef.current = nextStatus
      lastReportedHandlerRef.current = onStatusChangeRef.current
      setStatus(nextStatus)
      onStatusChangeRef.current?.(iconUrl, nextStatus)
    },
    [iconUrl],
  )

  // EN: Resolve browser-cached images immediately on mount so cached slots do not flash a loading state.
  // JA: ブラウザキャッシュ済みの画像はマウント直後に即時完了判定し、ローディング表示のちらつきを防止する。
  useEffect(() => {
    const img = imgRef.current
    if (!img || !img.complete) return
    if (img.naturalWidth > 0) {
      notifyOnce('loaded')
    } else {
      notifyOnce('error')
    }
  }, [notifyOnce])

  // EN: Offload uncached non-OBJ icon rendering on capable devices and write back synthesized PNGs to the server cache.
  // JA: 非低スペック端末で未キャッシュアイコンを表示する際、クライアント側で合成描画してサーバーキャッシュへ Write-Back 保存する。
  useEffect(() => {
    if (iconCached !== false || !serverId || !itemId || !renderHash || isLowSpecDevice()) return
    let cancelled = false
    const normalized = itemId.trim().toLowerCase()
    const [ns, name] = normalized.includes(':')
      ? normalized.split(':', 2)
      : ['minecraft', normalized]
    if (!ns || !name) return

    void requestClientRenderedIcon({
      serverId,
      namespace: ns,
      itemName: name,
      renderHash,
      tintColor,
    }).then((dataUrl) => {
      if (!cancelled && dataUrl && settledStatusRef.current === null) {
        setClientDataUrl(dataUrl)
      }
    })
    return () => {
      cancelled = true
    }
  }, [iconCached, serverId, itemId, renderHash, tintColor])

  const initialChar = displayName.charAt(0).toUpperCase() || '?'
  const dotStyle = DOT_SIZE_CLASSES[size]
  const resolvedSrc = clientDataUrl || iconUrl

  if (status === 'error') {
    return (
      <span
        className={`${FALLBACK_TEXT_CLASSES[size]} font-mono font-black text-pastel-blue dark:text-dream-neon-blue flex items-center justify-center w-full h-full`}
      >
        {initialChar}
      </span>
    )
  }

  return (
    <div className="relative w-full h-full flex items-center justify-center">
      {/* EN: Keep image mounted with opacity-0 while fetching so decoding starts immediately without blank gaps. / JA: 取得中も opacity-0 で DOM 維持してデコードを即時開始しつつ空白化を防ぐ。 */}
      <img
        ref={imgRef}
        src={resolvedSrc}
        alt={displayName}
        onLoad={() => notifyOnce('loaded')}
        onError={() => notifyOnce('error')}
        className={`w-full h-full object-contain [image-rendering:pixelated] transition-opacity duration-200 ${
          status === 'loaded' ? 'opacity-100' : 'opacity-0'
        }`}
      />

      {status === 'loading' && (
        <span
          role="status"
          aria-label={t('player_detail.icon_generating')}
          className="absolute inset-0 flex items-center justify-center rounded-xl bg-pastel-blue/15 dark:bg-dream-bg/40 animate-pulse pointer-events-none"
        >
          <span className={`inline-flex items-center ${dotStyle.gap}`} aria-hidden="true">
            <span
              className={`${dotStyle.dot} rounded-full bg-pastel-blue dark:bg-dream-neon-blue loading-dot loading-dot--1`}
            />
            <span
              className={`${dotStyle.dot} rounded-full bg-pastel-pink dark:bg-dream-neon-pink loading-dot loading-dot--2`}
            />
            <span
              className={`${dotStyle.dot} rounded-full bg-pastel-blue dark:bg-dream-neon-blue loading-dot loading-dot--3`}
            />
          </span>
        </span>
      )}
    </div>
  )
}

/**
 * EN: Render item icon with loading placeholder and initial-letter fallback when image URL is absent or fails.
 * JA: 生成・取得中のローディングアニメーションおよび画像未設定/失敗時の頭文字フォールバックを備えたアイテムアイコン表示コンポーネント。
 */
export default function PlayerItemIcon({
  iconUrl,
  displayName,
  size = 'sm',
  onStatusChange,
  serverId,
  itemId,
  renderHash,
  iconCached,
  tintColor,
}: Props) {
  if (!iconUrl) {
    const initialChar = displayName.charAt(0).toUpperCase() || '?'
    return (
      <span
        className={`${FALLBACK_TEXT_CLASSES[size]} font-mono font-black text-pastel-blue dark:text-dream-neon-blue flex items-center justify-center w-full h-full`}
      >
        {initialChar}
      </span>
    )
  }

  return (
    <ItemIconImageLoader
      key={iconUrl}
      iconUrl={iconUrl}
      displayName={displayName}
      size={size}
      onStatusChange={onStatusChange}
      serverId={serverId}
      itemId={itemId}
      renderHash={renderHash}
      iconCached={iconCached}
      tintColor={tintColor}
    />
  )
}

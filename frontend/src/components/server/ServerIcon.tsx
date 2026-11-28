'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server icon renderer displaying custom server-icon.png with fallback to edition default SVGs.
 * JA: 独自 server-icon.png を表示し、未設定時にエディション別デフォルト SVG へフォールバックするアイコンコンポーネント。
 */

import { useEffect, useState } from 'react'
import { MinecraftServer } from '@/types'
import {
  fetchServerIconUrl,
  getDefaultServerIcon,
  revokeServerIconUrl,
} from '@/lib/serverIcon'

interface Props {
  server: Pick<MinecraftServer, 'id' | 'server_type'> & {
    has_custom_icon?: boolean
  }
  /**
   * EN: Display size in pixels (rendered as a square container).
   * JA: 表示サイズ（ピクセル単位）。幅・高さ共通の正方形として描画。
   */
  size?: number
  /**
   * EN: Additional CSS classes applied to the outer container.
   * JA: 外側コンテナに追加適用するスタイルクラス。
   */
  className?: string
  /**
   * EN: Optional cache-busting counter to force re-fetching after icon upload or deletion.
   * JA: アイコンのアップロード・削除後に再取得を強制するためのキャッシュバスト用カウンタ。
   */
  refreshKey?: number
}

export default function ServerIcon({ server, size = 56, className = '', refreshKey = 0 }: Props) {
  const defaultSrc = getDefaultServerIcon(server.server_type)
  const [iconUrl, setIconUrl] = useState<string | null>(null)

  // EN: Fetch custom server-icon.png when present; fall back immediately to edition SVG when has_custom_icon is false.
  // JA: カスタムアイコンが存在する場合は server-icon.png を取得し、has_custom_icon が false の場合は即座にデフォルトSVGを表示する。
  useEffect(() => {
    let cancelled = false
    let objectUrl: string | null = null

    // EN: Reset to default icon first when switching servers or refreshing.
    // JA: サーバー切替時や更新時は一旦デフォルトへ戻す。
    setIconUrl(null)

    if (server.has_custom_icon === false) {
      return () => {
        cancelled = true
      }
    }

    fetchServerIconUrl(server.id, refreshKey)
      .then((url) => {
        if (cancelled) {
          revokeServerIconUrl(url)
          return
        }
        if (url) {
          objectUrl = url
          setIconUrl(url)
        }
      })
      .catch(() => {
        // EN: Keep default SVG icon if custom icon retrieval fails.
        // JA: 取得失敗時はデフォルトSVGアイコンのまま維持する。
      })

    return () => {
      cancelled = true
      revokeServerIconUrl(objectUrl)
    }
  }, [server.id, server.has_custom_icon, refreshKey])

  const src = iconUrl || defaultSrc

  return (
    <div
      className={`overflow-hidden bg-pastel-blue/20 flex items-center justify-center flex-shrink-0 shadow-btn ${className}`}
      style={{ width: size, height: size }}
    >
      <img
        src={src}
        alt={server.server_type}
        width={size}
        height={size}
        className="w-full h-full object-cover"
        // EN: Fallback to default edition icon if image decoding fails.
        // JA: 画像のデコードに失敗した場合はエディション別デフォルトアイコンへ差し替える。
        onError={(e) => {
          const img = e.target as HTMLImageElement
          if (img.src !== defaultSrc) img.src = defaultSrc
        }}
      />
    </div>
  )
}

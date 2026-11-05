'use client'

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
  server: Pick<MinecraftServer, 'id' | 'server_type'>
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
}

export default function ServerIcon({ server, size = 56, className = '' }: Props) {
  const defaultSrc = getDefaultServerIcon(server.server_type)
  const [iconUrl, setIconUrl] = useState<string | null>(null)

  // server-icon.png の取得を試みる。
  // 取得できた場合のみ Object URL に差し替え、できなければデフォルトのまま。
  useEffect(() => {
    let cancelled = false
    let objectUrl: string | null = null

    // サーバー切替時は一旦デフォルトへ戻す (前サーバーのアイコンが残らないように)。
    setIconUrl(null)

    fetchServerIconUrl(server.id)
      .then((url) => {
        if (cancelled) {
          // キャンセル済みなら生成した Object URL だけ解放する。
          revokeServerIconUrl(url)
          return
        }
        if (url) {
          objectUrl = url
          setIconUrl(url)
        }
      })
      .catch(() => { /* 失敗時はデフォルトアイコンのまま */ })

    return () => {
      cancelled = true
      revokeServerIconUrl(objectUrl)
    }
  }, [server.id])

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
        // server-icon.png 側で予期せぬエラーが起きた場合の保険として、
        // 読み込み失敗時はデフォルトアイコンへ差し替える。
        onError={(e) => {
          const img = e.target as HTMLImageElement
          if (img.src !== defaultSrc) img.src = defaultSrc
        }}
      />
    </div>
  )
}

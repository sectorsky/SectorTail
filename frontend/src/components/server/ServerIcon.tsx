'use client'
/**
 * [改修①-アイコン] サーバーアイコン表示コンポーネント。
 *
 * 目的:
 *   サーバー一覧画面 (ServerCard) とサーバー詳細画面、およびファイル管理画面の
 *   サーバー選択で使うアイコン描画を 1 コンポーネントに統一する。
 *   これにより、旧来発生していた「一覧 = SVG アイコン / 詳細 = 絵文字」という
 *   表示の不一致を解消し、すべての画面で同一の見た目に揃える。
 *
 * 表示ロジック (優先順位):
 *   1. サーバーディレクトリ直下の `server-icon.png`
 *      (GET /api/servers/{id}/icon を fetch + Blob で読み込み、Object URL 化して表示)。
 *      Minecraft 標準の server-icon.png をそのまま利用できるため、
 *      ユーザーがゲーム内サーバーリストと同じアイコンを管理画面上でも目にできる。
 *   2. server-icon.png が無い場合 / 初期作成直後の場合
 *      → エディション別のデフォルト SVG アイコン (lib/serverIcon.ts の
 *        SERVER_TYPE_ICONS。vanilla / bedrock / forge / neoforge / fabric /
 *        paper / purpur / folia / velocity / bungeecord / youer)。
 *   3. server-icon.png 取得中 (一瞬) もデフォルトアイコンを先に表示してちらつきを抑える。
 *
 * 互換性 (Windows / Ubuntu / Termux):
 *   - 本コンポーネントはブラウザのみで動作し、OS 依存処理は一切持たない。
 *   - 画像の有無判定はバックエンド (servers.py) 側に委譲済み。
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
  /** 表示サイズ (px)。w/h ともこの値で正方形に描画する。 */
  size?: number
  /** 外側コンテナに追加するクラス。 */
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

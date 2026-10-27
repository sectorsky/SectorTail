'use client'
/**
 * [改修①-アイコン] サーバーアイコン解決ユーティリティ。
 *
 * 目的:
 *   サーバー一覧画面 (ServerCard) とサーバー詳細画面 ([id]/page.tsx)、および
 *   ファイル管理画面のサーバー選択で表示するアイコンの「種類」を一元管理する。
 *
 * 優先順位:
 *   1. 各サーバーディレクトリ直下に `server-icon.png` が存在する場合
 *      → バックエンドの配信エンドポイント `GET /api/servers/{id}/icon` から読み込む
 *        (認証が必要なため fetch + Blob → Object URL で取得する)。
 *   2. 存在しない場合 / 初期作成直後 (JAR 未取得などでファイル未生成) の場合
 *      → エディション (server_type) に対応する静的 SVG アイコン
 *        (frontend/public/images/icon-*.svg) にフォールバックする。
 *   3. 未知の server_type の場合
 *      → 汎用アイコン (icon-grass.svg) にフォールバックする。
 *
 * 互換性 (Windows / Ubuntu / Termux):
 *   - 本モジュールはブラウザ側のみで動作し、パス結合や OS 依存 API は使わない。
 *   - アイコン実体の存在判定はバックエンド側 (os.path.isfile) で行うため、
 *     Termux のストレージ権限差異による挙動差は発生しない。
 */

import axios from 'axios'
import api from '@/lib/api'
import { logger } from '@/lib/logger'

/**
 * エディション (server_type) → デフォルトアイコン SVG の対応表。
 * サーバー一覧画面 (ServerCard) 側の既存マッピングを正とし、
 * 詳細画面・ファイル管理画面もこれに統一する (旧: 詳細画面は絵文字表示だった)。
 */
export const SERVER_TYPE_ICONS: Record<string, string> = {
  vanilla:    '/images/icon-vanilla.svg',
  paper:      '/images/icon-paper.svg',
  spigot:     '/images/icon-paper.svg',
  forge:      '/images/icon-forge.svg',
  neoforge:   '/images/icon-neoforge.svg',
  fabric:     '/images/icon-fabric.svg',
  bedrock:    '/images/icon-bedrock.svg',
  purpur:     '/images/icon-purpur.svg',
  folia:      '/images/icon-folia.svg',
  velocity:   '/images/icon-velocity.svg',
  bungeecord: '/images/icon-bungeecord.svg',
  youer:      '/images/icon-youer.svg',
}

/** 未知の server_type 用の汎用フォールバックアイコン。 */
export const SERVER_ICON_FALLBACK = '/images/icon-grass.svg'

/**
 * server_type からデフォルトアイコンのパスを返す (server-icon.png 不在時に使用)。
 */
export function getDefaultServerIcon(serverType: string): string {
  const key = (serverType || '').trim().toLowerCase()
  return SERVER_TYPE_ICONS[key] || SERVER_ICON_FALLBACK
}

// ── server-icon.png の読み込み (fetch → Blob → Object URL) ──────────────
//
// <img src> は Authorization ヘッダーを付けられないため、axios (api インスタンス)
// 経由で Bearer 認証付き fetch を行い、得られた画像 Blob から Object URL を生成する。
//
// 失敗 (404 = server-icon.png なし / 401 / ネットワークエラー) 時は null を返し、
// 呼び出し側 (<ServerIcon>) がデフォルトアイコンにフォールバックする。
//
// メモリ管理:
//   生成した Object URL は revokeServerIconUrl() で解放する。
//   <ServerIcon> 側が unmount / server 変更のタイミングで必ず呼ぶ。

/** 指定サーバーの server-icon.png を取得し、表示用 Object URL を返す。未取得時は null。 */
export async function fetchServerIconUrl(serverId: string): Promise<string | null> {
  try {
    const res = await api.get(`/servers/${serverId}/icon`, {
      responseType: 'blob',
      suppressErrorStatuses: [404],
    })
    // 念のため画像 MIME を確認 (エラーレスポンスが JSON で返った場合を除外)
    if (!res.data || (res.data.type && !res.data.type.startsWith('image/'))) return null
    return URL.createObjectURL(res.data)
  } catch (err) {
    // server-icon.png 未設定時の 404 は想定内の正常フォールバック状態のためエラー出力しない
    if (axios.isAxiosError(err) && err.response?.status === 404) {
      logger.debug(`Server custom icon not set (404 fallback): serverId=${serverId}`)
    }
    return null
  }
}

/** fetchServerIconUrl で生成した Object URL を解放する。 */
export function revokeServerIconUrl(url: string | null | undefined): void {
  if (url && url.startsWith('blob:')) {
    try { URL.revokeObjectURL(url) } catch {}
  }
}

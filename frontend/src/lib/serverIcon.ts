'use client';

/**
 * EN: Minecraft server edition icon SVG resolvers and fallback brand graphic utilities.
 * JA: MinecraftサーバーエディションごとのSVGアイコン解決およびフォールバックグラフィック関数。
 */

import axios from 'axios'
import api from '@/lib/api'
import { logger } from '@/lib/logger'

/**
 * EN: Mapping from server edition (server_type) to default icon asset SVG path.
 * JA: サーバーエディション（server_type）からデフォルトアイコンSVGパスへのマッピング表。
 */
export const SERVER_TYPE_ICONS: Record<string, string> = {
  vanilla:            '/images/icon-vanilla.svg',
  paper:              '/images/icon-paper.svg',
  spigot:             '/images/icon-paper.svg',
  forge:              '/images/icon-forge.svg',
  neoforge:           '/images/icon-neoforge.svg',
  fabric:             '/images/icon-fabric.svg',
  bedrock:            '/images/icon-bedrock.svg',
  purpur:             '/images/icon-purpur.svg',
  folia:              '/images/icon-folia.svg',
  velocity:           '/images/icon-velocity.svg',
  bungeecord:         '/images/icon-bungeecord.svg',
  youer:              '/images/icon-youer.svg',
  geyser_standalone:  '/images/icon-geyser.svg',
  bedrock_connect:    '/images/icon-bedrockconnect.svg',
  mc_xbox_broadcast:  '/images/icon-mcxboxbroadcast.svg',
  waterdogpe:         '/images/icon-waterdogpe.svg',
  viaproxy:           '/images/icon-viaproxy.svg',
}

/**
 * EN: Generic fallback icon path for unrecognized server types.
 * JA: 未知のserver_type向けの汎用フォールバックアイコンパス。
 */
export const SERVER_ICON_FALLBACK = '/images/icon-grass.svg'

/**
 * EN: Return default icon asset path for server type when server-icon.png is absent.
 * JA: server-icon.pngが存在しない場合にserver_typeからデフォルトアイコンパスを返す。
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

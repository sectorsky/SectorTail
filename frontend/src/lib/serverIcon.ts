'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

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

/**
 * EN: Fetch custom server-icon.png as an authenticated Blob and generate an Object URL.
 * JA: 認証付きリクエストで server-icon.png を取得し、プレビュー表示用 Object URL を生成する。
 */
export async function fetchServerIconUrl(
  serverId: string,
  cacheBust?: string | number,
): Promise<string | null> {
  try {
    const res = await api.get(`/servers/${serverId}/icon`, {
      responseType: 'blob',
      suppressErrorStatuses: [404],
      params: cacheBust !== undefined ? { t: cacheBust } : undefined,
    })
    // EN: Verify MIME type to exclude JSON error responses parsed as blobs.
    // JA: JSONエラーレスポンスがBlobとして扱われた場合を除外するためMIME型を検証。
    if (!res.data || (res.data.type && !res.data.type.startsWith('image/'))) return null
    return URL.createObjectURL(res.data)
  } catch (err) {
    // EN: A 404 response is normal fallback when custom icon is not set.
    // JA: カスタムアイコン未設定時の404は正常なフォールバック状態として処理。
    if (axios.isAxiosError(err) && err.response?.status === 404) {
      logger.debug(`Server custom icon not set (404 fallback): serverId=${serverId}`)
    }
    return null
  }
}

/**
 * EN: Revoke memory allocated for custom server icon Object URL.
 * JA: カスタムサーバーアイコンの Object URL 用に確保されたメモリを解放する。
 */
export function revokeServerIconUrl(url: string | null | undefined): void {
  if (url && url.startsWith('blob:')) {
    try {
      URL.revokeObjectURL(url)
    } catch {
      // EN: Ignore revocation failure when URL is already invalidated.
      // JA: 既に無効化されている場合の解放エラーは無視。
    }
  }
}

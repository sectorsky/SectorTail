/**
 * serverTypes.ts — サーバー種別 (Category) とサーバーアプリケーション (ServerType) の共通定義
 *
 * バックエンド `backend/services/server_download.py` の定義と 1:1 で対応し、
 * サーバー作成・インポート・設定・詳細・カード表示で共通利用する。
 */
import type { ServerCategory, ServerType } from '@/types'

/** 第1段階のサーバー種別 (カテゴリ) の順序付き一覧 */
export const SERVER_CATEGORIES: readonly ServerCategory[] = [
  'official',
  'mod',
  'plugin',
  'proxy',
  'hybrid',
] as const

/** カテゴリ → 所属するサーバーアプリケーションの順序付きマッピング */
export const SERVER_TYPES_BY_CATEGORY: Record<ServerCategory, readonly ServerType[]> = {
  official: ['vanilla', 'bedrock'],
  mod: ['forge', 'neoforge', 'fabric'],
  plugin: ['paper', 'purpur', 'folia'],
  proxy: ['velocity', 'bungeecord'],
  hybrid: ['youer'],
} as const

/** 全 11 種類のサーバーアプリケーション (カテゴリ順) */
export const ALL_SERVER_TYPES: readonly ServerType[] = [
  'vanilla',
  'bedrock',
  'forge',
  'neoforge',
  'fabric',
  'paper',
  'purpur',
  'folia',
  'velocity',
  'bungeecord',
  'youer',
] as const

/** サーバーアプリケーション → 親カテゴリの逆引きマップ */
export const SERVER_CATEGORY_MAP: Record<ServerType, ServerCategory> = {
  vanilla: 'official',
  bedrock: 'official',
  forge: 'mod',
  neoforge: 'mod',
  fabric: 'mod',
  paper: 'plugin',
  purpur: 'plugin',
  folia: 'plugin',
  velocity: 'proxy',
  bungeecord: 'proxy',
  youer: 'hybrid',
} as const

/** 文字列が有効な ServerType かを判定する型ガード */
export function isServerType(value: string | null | undefined): value is ServerType {
  if (!value) return false
  return Object.prototype.hasOwnProperty.call(SERVER_CATEGORY_MAP, value.toLowerCase())
}

/**
 * 既存の `server_type` から親カテゴリ (`ServerCategory`) を逆引きする。
 * レガシー値 (`spigot` 等) や未知の値に対しても安全にフォールバックする。
 */
export function getCategoryByServerType(
  serverType: ServerType | string | null | undefined,
): ServerCategory {
  const normalized = (serverType || '').trim().toLowerCase()
  if (normalized === 'spigot') return 'plugin'
  if (isServerType(normalized)) {
    return SERVER_CATEGORY_MAP[normalized]
  }
  return 'official'
}

/**
 * カテゴリ切り替え時に自動選択する先頭サーバーアプリケーションを返す。
 * Termux 環境で `bedrock` が無効化されている場合は同じカテゴリ内の有効項目を優先する。
 */
export function getDefaultServerTypeForCategory(
  category: ServerCategory,
  options?: { isTermux?: boolean },
): ServerType {
  const candidates = SERVER_TYPES_BY_CATEGORY[category] || SERVER_TYPES_BY_CATEGORY.official
  if (options?.isTermux) {
    const allowed = candidates.find((item) => item !== 'bedrock')
    if (allowed) return allowed
  }
  return candidates[0] || 'vanilla'
}

/** プロキシ系サーバー (`velocity` / `bungeecord`) かどうかを判定する */
export function isProxyServerType(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  return normalized === 'velocity' || normalized === 'bungeecord'
}

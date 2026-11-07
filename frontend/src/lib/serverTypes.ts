/**
 * EN: Server edition categories, software variants, and metadata definitions.
 * JA: サーバーエディションカテゴリ、ソフトウェア派生種別、およびメタデータ定義。
 */

import type { ServerCategory, ServerType } from '@/types'

/**
 * EN: Ordered list of server edition primary categories.
 * JA: 第1段階のサーバーエディション主カテゴリの順序付き一覧。
 */
export const SERVER_CATEGORIES: readonly ServerCategory[] = [
  'official',
  'mod',
  'plugin',
  'proxy',
  'crossplay',
  'hybrid',
] as const

/**
 * EN: Ordered mapping from edition category to supported server software applications.
 * JA: エディションカテゴリからサポートされるサーバーソフトウェアアプリケーションへの順序付きマッピング。
 */
export const SERVER_TYPES_BY_CATEGORY: Record<ServerCategory, readonly ServerType[]> = {
  official: ['vanilla', 'bedrock'],
  mod: ['forge', 'neoforge', 'fabric'],
  plugin: ['paper', 'purpur', 'folia'],
  proxy: [
    'velocity',
    'bungeecord',
    'waterdogpe',
    'viaproxy',
  ],
  crossplay: [
    'geyser_standalone',
    'bedrock_connect',
    'mc_xbox_broadcast',
  ],
  hybrid: ['youer'],
} as const

/**
 * EN: All 16 supported server applications ordered by primary category.
 * JA: カテゴリ順に配列された全16種類のサーバーアプリケーション。
 */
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
  'waterdogpe',
  'viaproxy',
  'geyser_standalone',
  'bedrock_connect',
  'mc_xbox_broadcast',
  'youer',
] as const

/**
 * EN: Reverse mapping from server application to parent category.
 * JA: サーバーアプリケーションから親カテゴリへの逆引きマップ。
 */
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
  waterdogpe: 'proxy',
  viaproxy: 'proxy',
  geyser_standalone: 'crossplay',
  bedrock_connect: 'crossplay',
  mc_xbox_broadcast: 'crossplay',
  youer: 'hybrid',
} as const

/**
 * EN: Type guard checking whether string is a valid ServerType.
 * JA: 文字列が有効なServerTypeであるかを検証する型ガード関数。
 */
export function isServerType(value: string | null | undefined): value is ServerType {
  if (!value) return false
  return Object.prototype.hasOwnProperty.call(SERVER_CATEGORY_MAP, value.toLowerCase())
}

/**
 * EN: Resolve parent category for a given server type.
 * JA: 指定されたserver_typeに対応する親カテゴリを逆引き解決する。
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
 * EN: Return default server software application for selected category.
 * JA: 選択カテゴリに応じた既定サーバーアプリケーションを返す。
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

/**
 * EN: Fixed set of proxy and cross-play companion server edition identifiers.
 * JA: プロキシおよびクロスプレイ・接続補助サーバーエディションの識別子一覧。
 */
const PROXY_SERVER_TYPES: readonly string[] = [
  'velocity',
  'bungeecord',
  'waterdogpe',
  'viaproxy',
  'geyser_standalone',
  'bedrock_connect',
  'mc_xbox_broadcast',
]

/**
 * EN: Check whether server type is a proxy or cross-play companion server (non-gameplay-world edition).
 * JA: 指定サーバー種別がプロキシまたはクロスプレイ・接続補助サーバー（ワールド不保持）であるかを判定する。
 */
export function isProxyServerType(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  return PROXY_SERVER_TYPES.includes(normalized)
}

/**
 * EN: Check whether server type specifically belongs to cross-play and companion category.
 * JA: 指定サーバー種別がクロスプレイ・接続補助カテゴリに属するかを判定する。
 */
export function isCrossplayServerType(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  return (SERVER_TYPES_BY_CATEGORY.crossplay as readonly string[]).includes(normalized)
}

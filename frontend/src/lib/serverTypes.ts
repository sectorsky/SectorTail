// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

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

const PLUGIN_CAPABLE_PROXIES: readonly string[] = ['velocity', 'bungeecord', 'waterdogpe']

/**
 * EN: Check whether a proxy server edition supports installable proxy plugins (Velocity, BungeeCord, WaterdogPE).
 * JA: Velocity / BungeeCord / WaterdogPE などプラグイン導入に対応したプロキシ種別かを判定する。
 */
export function isPluginCapableProxy(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  return PLUGIN_CAPABLE_PROXIES.includes(normalized)
}

/**
 * EN: Check whether a server type runs unmodified official Vanilla or Bedrock software without plugin/mod loaders.
 * JA: Mod やプラグインローダーを持たない公式 Vanilla / Bedrock サーバー種別であるかを判定する。
 */
export function isVanillaOrBedrockType(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  return normalized === 'vanilla' || normalized === 'bedrock'
}

/**
 * EN: Check whether a server edition supports the integrated Mods & Plugins management screen.
 * JA: Mod・プラグイン統合管理画面を利用可能なサーバーエディションかを判定する。
 */
export function supportsModsOrPlugins(serverType: string | null | undefined): boolean {
  const normalized = (serverType || '').trim().toLowerCase()
  if (!normalized) return false
  if (isVanillaOrBedrockType(normalized)) return false
  return !isProxyServerType(normalized) || isPluginCapableProxy(normalized)
}

/**
 * EN: Whether players connect with the Bedrock protocol, which uses UDP and separate address and port boxes.
 * JA: 統合版の方式で接続する種別かどうか。UDP を使い、アドレスとポートを別々の欄に入力する。
 */
export function usesBedrockProtocol(serverType: string | null | undefined): boolean {
  return ['bedrock', 'geyser_standalone', 'bedrock_connect', 'waterdogpe'].includes((serverType || '').trim().toLowerCase())
}

/**
 * EN: Supported Java LTS major versions ordered from newest to oldest.
 * JA: サポート対象の Java LTS メジャーバージョン一覧（新しい順）。
 */
export const SUPPORTED_JAVA_LTS_VERSIONS = [25, 21, 17, 11, 8] as const

const MOD_LOADER_SERVER_TYPES: readonly string[] = ['forge', 'neoforge', 'fabric', 'youer']

/**
 * EN: Determine the recommended Java LTS major version for a given Minecraft version and server type.
 * JA: 指定された Minecraft バージョンおよびサーバー種別に対する推奨 Java LTS メジャーバージョンを判定する。
 */
export function getRecommendedJava(
  mcVersion: string | null | undefined,
  serverType?: string | null | undefined,
): number {
  const stype = (serverType || '').trim().toLowerCase()
  if (stype === 'bedrock') return 25
  if (isProxyServerType(stype)) return 21

  const clean = (mcVersion || '').trim()
  if (!clean || clean.toLowerCase() === 'latest') {
    return MOD_LOADER_SERVER_TYPES.includes(stype) ? 21 : 25
  }

  if (clean === '26' || clean.startsWith('26.')) {
    return 25
  }

  // EN: Parse standard 1.x.y Minecraft version strings to distinguish 1.20.5+ (Java 21), 1.17-1.20.4 (Java 17), and <=1.16.5 (Java 8).
  // JA: 標準の 1.x.y 形式の Minecraft バージョンを解析し、1.20.5以降（Java 21）、1.17〜1.20.4（Java 17）、1.16.5以下（Java 8）を判定する。
  const mcMatch = clean.match(/^1\.(\d+)(?:\.(\d+))?(?:$|[-+_a-zA-Z])/)
  if (mcMatch) {
    const minor = parseInt(mcMatch[1], 10)
    const patch = mcMatch[2] ? parseInt(mcMatch[2], 10) : 0
    if (minor >= 26) return 25
    if (minor >= 21 || (minor === 20 && patch >= 5)) return 21
    if ((minor >= 17 && minor <= 19) || (minor === 20 && patch <= 4)) return 17
    if (minor >= 1 && minor <= 16) return 8
  }

  // EN: Fallback to modern LTS (21 for mod loaders, 25 for general/unknown versions) rather than legacy Java 8.
  // JA: パース不能なバージョン文字列の場合は Java 8 ではなく最新系の LTS（Mod系は 21、それ以外は 25）へフォールバックする。
  return MOD_LOADER_SERVER_TYPES.includes(stype) ? 21 : 25
}

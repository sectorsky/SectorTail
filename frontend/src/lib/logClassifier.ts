// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Minecraft server log line classifier and shared light/dark syntax styling tokens for console and log viewers.
 * JA: コンソール画面およびログ閲覧画面で共通利用する、Minecraftサーバーログ行の分類とライト・ダーク両対応の配色定義モジュール。
 */

import type { ServerLogLevel } from '@/types'

export const SEVERITY_CATEGORIES = ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL'] as const
export type ConsoleSeverityCategory = (typeof SEVERITY_CATEGORIES)[number]

export const CONSOLE_VIEWPORT_BG_CLS = 'bg-white/50 dark:bg-gray-950'
export const CONSOLE_HEADER_BG_CLS =
  'bg-pastel-blue/10 dark:bg-dream-surface border-b border-pastel-blue/20 dark:border-dream-border'

export const LOG_LEVEL_TEXT_CLS: Record<ServerLogLevel, string> = {
  ERROR: 'text-red-600 dark:text-red-400 font-semibold',
  WARN: 'text-yellow-600 dark:text-yellow-400',
  INFO: 'text-blue-600 dark:text-green-400',
  DEBUG: 'text-purple-600 dark:text-purple-300',
  OTHER: 'text-gray-700 dark:text-gray-300',
}

export const LOG_LEVEL_BADGE_CLS: Record<ServerLogLevel, string> = {
  ERROR: 'bg-red-100 text-red-700 border-red-300 dark:bg-red-500/25 dark:text-red-300 dark:border-red-500/40',
  WARN: 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-yellow-500/25 dark:text-yellow-200 dark:border-yellow-500/40',
  INFO: 'bg-blue-100 text-blue-700 border-blue-300 dark:bg-emerald-500/20 dark:text-green-300 dark:border-emerald-500/30',
  DEBUG: 'bg-purple-100 text-purple-700 border-purple-300 dark:bg-purple-500/20 dark:text-purple-300 dark:border-purple-500/30',
  OTHER: 'bg-gray-200/80 text-gray-700 border-gray-300 dark:bg-gray-500/20 dark:text-gray-300 dark:border-gray-500/30',
}

export const LOG_LEVEL_ROW_BG_CLS: Record<ServerLogLevel, string> = {
  ERROR: 'bg-red-50/80 hover:bg-red-100/70 dark:bg-red-950/35 dark:hover:bg-red-950/50',
  WARN: 'bg-amber-50/70 hover:bg-amber-100/60 dark:bg-yellow-950/20 dark:hover:bg-yellow-950/35',
  INFO: 'hover:bg-pastel-blue/15 dark:hover:bg-white/5',
  DEBUG: 'hover:bg-purple-50/60 dark:hover:bg-white/5',
  OTHER: 'hover:bg-pastel-blue/15 dark:hover:bg-white/5',
}

const LOG_LINE_COLOR_RULES: Array<[RegExp, string]> = [
  [/\[ERROR\]|\b(?:ERROR|FATAL|SEVERE)\b/i, LOG_LEVEL_TEXT_CLS.ERROR],
  [/\[WARN\]|\bWARN(?:ING)?\b/i, LOG_LEVEL_TEXT_CLS.WARN],
  [/\[Sector-?Tail\]/, 'text-cyan-600 dark:text-cyan-400'],
  [/joined the game|logged in|has connected/i, 'text-emerald-600 dark:text-emerald-400'],
  [/left the game|lost connection|has disconnected/i, 'text-orange-500 dark:text-orange-300'],
  [/issued server command/i, 'text-purple-600 dark:text-purple-300'],
  [/\b(?:DEBUG|TRACE)\b/i, LOG_LEVEL_TEXT_CLS.DEBUG],
  [/\[INFO\]|\bINFO\b/i, LOG_LEVEL_TEXT_CLS.INFO],
]

const STATED_LEVEL = /\[(?:[^\]\s]*[ \w-]*\/)?(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|SEVERE|FATAL|CRITICAL)\]/i
const LEVEL_NAMES: Record<string, ServerLogLevel> = { TRACE: 'DEBUG', WARNING: 'WARN', SEVERE: 'ERROR', FATAL: 'ERROR', CRITICAL: 'ERROR' }

/**
 * EN: Level written in brackets, such as "[INFO]" or "[Server thread/WARN]". It outranks words like "error" that merely
 *     appear in a logger's name or in the message.
 * JA: 「[INFO]」や「[Server thread/WARN]」のように、行に明記されたレベル。ロガー名や本文にたまたま含まれる
 *     「error」などの言葉より優先する。
 */
export function getStatedLogLevel(line: string): ServerLogLevel | null {
  const found = STATED_LEVEL.exec(line)?.[1]?.toUpperCase()
  return found ? LEVEL_NAMES[found] ?? (found as ServerLogLevel) : null
}

/**
 * EN: Resolve light/dark text color class for a console or archive log line.
 * JA: コンソールや過去ログ行に適用するライト・ダーク両対応の文字色クラスを解決する。
 */
export function getLogLineColorClass(line: string, fallbackLevel?: ServerLogLevel): string {
  const stated = getStatedLogLevel(line)
  if (stated === 'ERROR' || stated === 'WARN') return LOG_LEVEL_TEXT_CLS[stated]
  for (const [re, cls] of LOG_LINE_COLOR_RULES) {
    if (stated && (cls === LOG_LEVEL_TEXT_CLS.ERROR || cls === LOG_LEVEL_TEXT_CLS.WARN)) continue
    if (re.test(line)) return cls
  }
  if (fallbackLevel && LOG_LEVEL_TEXT_CLS[fallbackLevel]) {
    return LOG_LEVEL_TEXT_CLS[fallbackLevel]
  }
  return LOG_LEVEL_TEXT_CLS.OTHER
}

export interface ILogClassifier {
  getCategories(line: string): string[]
}

export class CommonLogClassifier implements ILogClassifier {
  getCategories(line: string): string[] {
    const cats: string[] = []
    if (/\bDEBUG\b|\bTRACE\b/i.test(line)) cats.push('DEBUG')
    if (/\bINFO\b/i.test(line)) cats.push('INFO')
    if (/\bWARN(?:ING)?\b/i.test(line)) cats.push('WARN')
    if (/\bERROR\b|\bSEVERE\b/i.test(line)) cats.push('ERROR')
    if (/\bFATAL\b/i.test(line)) cats.push('FATAL')
    if (/Starting minecraft server version|Loading properties|Starting server|Done \([\d.]+s\)/i.test(line)) cats.push('StartUp')
    if (/Stopping server|Saving chunks for level|Closing Thread/i.test(line)) cats.push('Shutdown')
    if (/Preparing level|Preparing start region for dimension/i.test(line)) cats.push('WorldInit')
    if (/Saved the world|Saving chunks/i.test(line)) cats.push('WorldSave')
    if (/Network|Connection|Disconnect|joined the game|left the game/i.test(line)) cats.push('Network')
    if (/Loading properties|Config/i.test(line)) cats.push('Config')
    if (/Java HotSpot|JVM|UnsupportedClassVersionError|Exception in thread/i.test(line)) cats.push('JavaJVMWarning')
    return cats
  }
}

export class BedrockLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Level prepared|Loading level/i.test(line)) cats.push('LevelLoad')
    if (/IPv4 supported|IPv6 supported|Server started|Player connected|Player disconnected/i.test(line)) cats.push('Network')
    if (/Telemetry/i.test(line)) cats.push('Telemetry')
    if (/Log Level/i.test(line)) cats.push('LogSetting')
    return cats
  }
}

export class PaperLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Paper version|This server is running (?:Paper|Purpur|Folia)/i.test(line)) cats.push('PaperInfo')
    if (/You are running an outdated version|update available/i.test(line)) cats.push('UpdateWarning')
    if (/\[.*\] Loading|\[.*\] Enabling/i.test(line)) cats.push('PluginInit')
    if (/Timings|Profiler|Spark/i.test(line)) cats.push('Profiler')
    return cats
  }
}

export class FabricLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Loading \d+ mods|Fabric Loader/i.test(line)) cats.push('FabricLoaderInit')
    if (/Downloading/i.test(line)) cats.push('FabricDependencyDownload')
    if (/\[FabricLoader\]/i.test(line)) cats.push('FabricModList')
    if (/\[.*\] Loading/i.test(line)) cats.push('FabricModLoad')
    if (/Failed to load mod|Could not find required mod/i.test(line)) cats.push('FabricModError')
    if (/Configuration error/i.test(line)) cats.push('FabricConfigError')
    if (/Initializing world/i.test(line)) cats.push('FabricWorldInit')
    return cats
  }
}

export class ForgeLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Forge mod loading|MinecraftForge|NeoForge/i.test(line)) cats.push('ForgeInfo')
    if (/Loading tweak class|Calling tweak class|ModLauncher/i.test(line)) cats.push('ForgeLoading')
    if (/ModList/i.test(line)) cats.push('ForgeModList')
    if (/FML|Mod loading/i.test(line)) cats.push('ForgeModLoad')
    if (/MissingModsException|Failed to load/i.test(line)) cats.push('ForgeModError')
    if (/Config error/i.test(line)) cats.push('ForgeConfigError')
    if (/Loading dimension/i.test(line)) cats.push('ForgeWorldInit')
    if (/Mixin/i.test(line)) cats.push('ForgeMixin')
    return cats
  }
}

export class ProxyLogClassifier extends CommonLogClassifier {
  getCategories(line: string): string[] {
    const cats = super.getCategories(line)
    if (/Velocity|BungeeCord|Waterfall|Waterdog|Geyser|ViaProxy|Listening on/i.test(line)) cats.push('ProxyInit')
    if (/connected to|switched server|server connector|backend/i.test(line)) cats.push('BackendConnect')
    if (/Loaded plugin|Enabling plugin/i.test(line)) cats.push('PluginInit')
    return cats
  }
}

/**
 * EN: Normalize concrete server_type identifiers to classifier category families.
 * JA: 個別の server_type 識別子をログ分類ファミリキーへ正規化する。
 */
export function normalizeLogClassifierFamily(serverType: string): 'bedrock' | 'paper' | 'fabric' | 'forge' | 'proxy' | 'common' {
  const st = (serverType || '').toLowerCase()
  if (st === 'bedrock') return 'bedrock'
  if (st === 'paper' || st === 'purpur' || st === 'folia') return 'paper'
  if (st === 'fabric') return 'fabric'
  if (st === 'forge' || st === 'neoforge' || st === 'youer' || st === 'arclight' || st === 'mohist' || st === 'catserver' || st === 'banner') {
    return 'forge'
  }
  if (st === 'velocity' || st === 'bungeecord' || st === 'waterfall' || st === 'waterdogpe' || st === 'geyser_standalone' || st === 'viaproxy') {
    return 'proxy'
  }
  return 'common'
}

export function getClassifier(serverType: string): ILogClassifier {
  switch (normalizeLogClassifierFamily(serverType)) {
    case 'bedrock':
      return new BedrockLogClassifier()
    case 'paper':
      return new PaperLogClassifier()
    case 'fabric':
      return new FabricLogClassifier()
    case 'forge':
      return new ForgeLogClassifier()
    case 'proxy':
      return new ProxyLogClassifier()
    default:
      return new CommonLogClassifier()
  }
}

/**
 * EN: Evaluate whether a classified log line passes the selected Level (OR within levels) AND Event Category (OR within categories) filter.
 * JA: 重要度レベル群とイベントカテゴリ群の AND 複合フィルタ条件にログ行が合致するかを判定する。
 */
export function matchesLevelAndCategory(lineCategories: string[], selectedFilters: string[]): boolean {
  if (selectedFilters.length === 0) return true
  const levelSet = new Set<string>(SEVERITY_CATEGORIES)
  const selectedLevels = selectedFilters.filter((c) => levelSet.has(c))
  const selectedEvents = selectedFilters.filter((c) => !levelSet.has(c))
  const levelOk = selectedLevels.length === 0 || selectedLevels.some((l) => lineCategories.includes(l))
  const eventOk = selectedEvents.length === 0 || selectedEvents.some((c) => lineCategories.includes(c))
  return levelOk && eventOk
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Purpose presets, memory tier definitions, EULA helpers, and JVM memory string parsers for server creation.
 * JA: サーバー作成用の用途別プリセット、メモリティア定義、EULA 判定、および JVM メモリ表記パーサー。
 */

import { isProxyServerType } from '@/lib/serverTypes'
import type { ServerType } from '@/types'

/**
 * EN: Purpose preset definition used to pre-populate recommended software and memory settings.
 * JA: 推奨ソフトウェアとメモリ設定を一括入力する用途別プリセット定義。
 */
export interface CreateServerPreset {
  id: 'friends_survival' | 'pure_vanilla' | 'light_mod' | 'bedrock'
  labelKey: string
  descKey: string
  serverType: ServerType
  minMemory: string
  maxMemory: string
  port?: string
}

export const CREATE_SERVER_PRESETS: readonly CreateServerPreset[] = [
  {
    id: 'friends_survival',
    labelKey: 'servers.preset_friends_survival',
    descKey: 'servers.preset_friends_survival_desc',
    serverType: 'paper',
    minMemory: '2G',
    maxMemory: '4G',
  },
  {
    id: 'pure_vanilla',
    labelKey: 'servers.preset_pure_vanilla',
    descKey: 'servers.preset_pure_vanilla_desc',
    serverType: 'vanilla',
    minMemory: '2G',
    maxMemory: '4G',
  },
  {
    id: 'light_mod',
    labelKey: 'servers.preset_light_mod',
    descKey: 'servers.preset_light_mod_desc',
    serverType: 'fabric',
    minMemory: '4G',
    maxMemory: '6G',
  },
  {
    id: 'bedrock',
    labelKey: 'servers.preset_bedrock',
    descKey: 'servers.preset_bedrock_desc',
    serverType: 'bedrock',
    minMemory: '1G',
    maxMemory: '2G',
    port: '19132',
  },
] as const

/**
 * EN: Memory quick-pick tier option shared by server creation and runtime settings.
 * JA: サーバー新規作成およびランタイム設定で共有するメモリクイック選択ティア定義。
 */
export interface MemoryPresetTier {
  id: string
  label: string
  minMemory: string
  maxMemory: string
  maxMb: number
}

export const MEMORY_PRESET_TIERS: readonly MemoryPresetTier[] = [
  { id: '2g', label: '2 GB', minMemory: '1G', maxMemory: '2G', maxMb: 2048 },
  { id: '4g', label: '4 GB', minMemory: '2G', maxMemory: '4G', maxMb: 4096 },
  { id: '6g', label: '6 GB', minMemory: '4G', maxMemory: '6G', maxMb: 6144 },
  { id: '8g', label: '8 GB', minMemory: '4G', maxMemory: '8G', maxMb: 8192 },
] as const

/**
 * EN: Memory for a preset, lowered when it would take more than about 60% of the machine.
 * JA: プリセットのメモリ容量。端末全体の約 6 割を超える場合は、収まる容量まで下げる。
 */
export function fitPresetMemory(preset: CreateServerPreset, hostMemoryTotalMb: number | null): { min_memory: string; max_memory: string } {
  const wanted = { min_memory: preset.minMemory, max_memory: preset.maxMemory }
  const wantedMb = parseJvmMemoryMb(preset.maxMemory) ?? 0
  if (hostMemoryTotalMb === null || wantedMb <= hostMemoryTotalMb * 0.6) return wanted
  const tier = [...MEMORY_PRESET_TIERS].reverse().find((item) => item.maxMb <= hostMemoryTotalMb * 0.6) ?? MEMORY_PRESET_TIERS[0]
  return tier.maxMb < wantedMb ? { min_memory: tier.minMemory, max_memory: tier.maxMemory } : wanted
}

/**
 * EN: Companion server types that operate without requiring Minecraft EULA acceptance.
 * JA: Minecraft EULA 同意を必要としないプロキシ・補助サーバー種別。
 */
const NO_EULA_TYPES = new Set<string>([
  'bedrock',
  'velocity',
  'bungeecord',
  'waterdogpe',
  'geyser_standalone',
  'bedrock_connect',
  'mc_xbox_broadcast',
  'viaproxy',
])

/**
 * EN: Return whether the given server type requires explicit Java Edition EULA agreement on creation.
 * JA: 指定されたサーバー種別が作成時の明示的な Java 版 EULA 同意を必須とするかを返す。
 */
export function requiresExplicitEula(serverType: ServerType | string): boolean {
  const norm = (serverType || '').trim().toLowerCase()
  return !NO_EULA_TYPES.has(norm) && !isProxyServerType(norm)
}

/**
 * EN: Parse a JVM heap memory string (e.g. '2G', '2048M', '4096') into megabytes, or null if invalid.
 * JA: JVM ヒープメモリ指定文字列（例: '2G', '2048M', '4096'）を MB 単位の数値へ変換する（不正時は null）。
 */
export function parseJvmMemoryMb(raw: string | null | undefined): number | null {
  const s = (raw || '').trim().toUpperCase()
  if (!s) return null
  const match = /^(\d+(?:\.\d+)?)\s*([MGK]?)$/.exec(s)
  if (!match) return null
  const num = Number(match[1])
  if (!Number.isFinite(num) || num <= 0) return null
  const unit = match[2] || 'M'
  if (unit === 'G') return Math.round(num * 1024)
  if (unit === 'K') return Math.max(1, Math.round(num / 1024))
  return Math.round(num)
}

/**
 * EN: Extract an explicit `-Xmx` override value in MB from free-form JVM argument text, if present.
 * JA: 自由入力の JVM 引数文字列に `-Xmx` 指定が含まれる場合にその容量を MB 単位で抽出する。
 */
export function extractXmxFromJvmArgsMb(jvmArgs: string | null | undefined): number | null {
  if (!jvmArgs) return null
  const matches = jvmArgs.match(/-Xmx(\d+(?:\.\d+)?[MGKmgk]?)/g)
  if (!matches || matches.length === 0) return null
  const last = matches[matches.length - 1].slice(4)
  return parseJvmMemoryMb(last)
}

/**
 * EN: Compare two dotted Minecraft version strings chronologically across up to four numeric segments.
 * JA: ドット区切りの Minecraft バージョン文字列同士を最大 4 セグメントの数値で前後比較する。
 */
export function compareMcVersions(targetVer: string, currentVer: string): number | null {
  const parseSegs = (v: string): number[] | null => {
    const cleaned = (v || '').trim().replace(/^v/i, '')
    const m = /^(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.(\d+))?/.exec(cleaned)
    if (!m) return null
    return [Number(m[1] || 0), Number(m[2] || 0), Number(m[3] || 0), Number(m[4] || 0)]
  }
  const a = parseSegs(targetVer)
  const b = parseSegs(currentVer)
  if (!a || !b) return null
  for (let i = 0; i < 4; i += 1) {
    if (a[i] !== b[i]) return a[i] - b[i]
  }
  return 0
}

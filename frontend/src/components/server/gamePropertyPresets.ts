// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Game property presets, common basic-view key whitelist, and enum localization helpers for server.properties.
 * JA: server.properties 用のプリセット定義、簡易表示モード対象キー一覧、および選択肢多言語化ヘルパー。
 */

/**
 * EN: Preset descriptor applying common gameplay and access rules across Java and Bedrock editions.
 * JA: Java 版・Bedrock 版共通でゲームプレイおよびアクセス制御設定を一括反映するプリセット定義。
 */
export interface GamePropertyPreset {
  id: 'friends_survival' | 'creative' | 'public_pvp'
  labelKey: string
  descKey: string
  values: Record<string, string | boolean | number>
}

export const GAME_PROPERTY_PRESETS: readonly GamePropertyPreset[] = [
  {
    id: 'friends_survival',
    labelKey: 'server_properties.preset_friends_survival',
    descKey: 'server_properties.preset_friends_survival_desc',
    values: {
      gamemode: 'survival',
      difficulty: 'normal',
      pvp: true,
      'white-list': true,
      'allow-list': true,
      'enforce-whitelist': true,
      'online-mode': true,
      hardcore: false,
      'allow-cheats': false,
    },
  },
  {
    id: 'creative',
    labelKey: 'server_properties.preset_creative',
    descKey: 'server_properties.preset_creative_desc',
    values: {
      gamemode: 'creative',
      difficulty: 'peaceful',
      pvp: false,
      'allow-flight': true,
      'allow-cheats': true,
      'spawn-monsters': false,
      'online-mode': true,
    },
  },
  {
    id: 'public_pvp',
    labelKey: 'server_properties.preset_public_pvp',
    descKey: 'server_properties.preset_public_pvp_desc',
    values: {
      gamemode: 'survival',
      difficulty: 'hard',
      pvp: true,
      'white-list': false,
      'allow-list': false,
      'online-mode': true,
      'spawn-protection': 16,
    },
  },
] as const

/**
 * EN: Core everyday server.properties keys displayed when Simple Mode is active.
 * JA: 簡易設定モード時に優先表示する代表的な server.properties キー一覧。
 */
export const COMMON_SIMPLE_PROPERTY_KEYS: ReadonlySet<string> = new Set([
  'gamemode',
  'difficulty',
  'max-players',
  'pvp',
  'white-list',
  'allow-list',
  'view-distance',
  'online-mode',
  'allow-flight',
  'allow-cheats',
  'spawn-protection',
  'server-name',
])

/**
 * EN: Normalize property option identifier into an i18n-safe key segment (replacing ':' and '-' with '_').
 * JA: プロパティ選択肢の識別子を i18n キー安全な表記（':' や '-' を '_' へ置換）へ正規化する。
 */
export function sanitizePropertyEnumKey(propKey: string, optionValue: string): string {
  const k = propKey.replace(/[^a-zA-Z0-9_]/g, '_')
  const v = optionValue.replace(/[^a-zA-Z0-9_]/g, '_')
  return `server_properties_enums.${k}.${v}`
}

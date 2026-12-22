// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tab definitions, form state initialization, and per-tab dirty tracking helpers for server settings.
 * JA: サーバー個別設定画面のタブ定義、フォーム初期化、およびタブ別未保存判定ヘルパー。
 */

import { MinecraftServer, ServerDiscordCustomizationConfig } from '@/types'
import { createDefaultServerDiscordConfig } from '@/lib/discordHelpers'
import { decodeMotdFromProperties } from '@/lib/motd'

export type ServerSettingsTabId =
  | 'general'
  | 'runtime'
  | 'properties'
  | 'world'
  | 'integrations'
  | 'maintenance'

export type SaveableTabId = 'general' | 'runtime' | 'integrations' | 'maintenance'

export const SETTINGS_INPUT_CLS =
  'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white'

export const SETTINGS_PINK_INPUT_CLS =
  'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono'

export interface ServerSettingsTabMeta {
  id: ServerSettingsTabId
  labelKey: string
}

export const SERVER_SETTINGS_TABS: readonly ServerSettingsTabMeta[] = [
  { id: 'general', labelKey: 'server_settings.tab_general' },
  { id: 'runtime', labelKey: 'server_settings.tab_runtime' },
  { id: 'properties', labelKey: 'server_settings.tab_properties' },
  { id: 'world', labelKey: 'server_settings.tab_world' },
  { id: 'integrations', labelKey: 'server_settings.tab_integrations' },
  { id: 'maintenance', labelKey: 'server_settings.tab_maintenance' },
]

const VALID_TAB_IDS = new Set<string>(SERVER_SETTINGS_TABS.map((tab) => tab.id))

export function parseServerSettingsTab(raw: string | null | undefined): ServerSettingsTabId {
  if (raw && VALID_TAB_IDS.has(raw)) {
    return raw as ServerSettingsTabId
  }
  return 'general'
}

export interface ServerSettingsForm {
  display_name: string
  server_type: string
  motd: string
  port: string
  port_secondary: string
  max_memory: string
  min_memory: string
  jvm_args: string
  launch_file: string
  java_version: string
  memory_max_mb: string
  cpu_quota_percent: string
  auto_start_on_boot: boolean
  auto_restart_on_crash: boolean
  max_crash_restarts: number
  crash_restart_delay_sec: number
  metrics_retention_days: string
  maintenance_mode: boolean
  discord_bot_token: string
  discord_bot_token_mode: 'credential' | 'direct'
  discord_bot_credential_id: string
  clear_discord_bot_token: boolean
  discord_channel_id: string
  discord_webhook_url: string
  discord_auto_start_mode: 'backend_boot' | 'server_lifecycle' | 'manual'
  discord_chat_relay_enabled: boolean
  discord_allowed_role_ids: string
  discord_config: ServerDiscordCustomizationConfig
  dynmap_url: string
  rcon_enabled: boolean
  rcon_port: string
}

export type ServerSettingsDirtyMap = Record<ServerSettingsTabId, boolean>

const TAB_FIELDS: Record<SaveableTabId, (keyof ServerSettingsForm)[]> = {
  general: ['display_name', 'motd', 'port', 'port_secondary'],
  runtime: [
    'launch_file',
    'max_memory',
    'min_memory',
    'jvm_args',
    'java_version',
    'memory_max_mb',
    'cpu_quota_percent',
    'auto_start_on_boot',
    'auto_restart_on_crash',
    'max_crash_restarts',
    'crash_restart_delay_sec',
  ],
  integrations: [
    'rcon_enabled',
    'rcon_port',
    'dynmap_url',
    'discord_channel_id',
    'discord_bot_token',
    'discord_bot_token_mode',
    'discord_bot_credential_id',
    'clear_discord_bot_token',
    'discord_webhook_url',
    'discord_auto_start_mode',
    'discord_chat_relay_enabled',
    'discord_allowed_role_ids',
    'discord_config',
  ],
  maintenance: ['server_type', 'metrics_retention_days', 'maintenance_mode'],
}

export function isSafeHttpUrl(url: string): boolean {
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'http:' || parsed.protocol === 'https:'
  } catch {
    return false
  }
}

export function areFlatRecordsEqual(
  a: Record<string, unknown>,
  b: Record<string, unknown>,
): boolean {
  const keysA = Object.keys(a)
  const keysB = Object.keys(b)
  if (keysA.length !== keysB.length) return false
  for (const key of keysA) {
    if (!Object.prototype.hasOwnProperty.call(b, key)) return false
    if (String(a[key] ?? '') !== String(b[key] ?? '')) return false
  }
  return true
}

export function createInitialServerSettingsForm(server: MinecraftServer): ServerSettingsForm {
  const extServer = server as MinecraftServer & {
    rcon_enabled?: boolean
    rcon_port?: number | null
  }
  return {
    display_name: server.display_name,
    server_type: server.server_type || 'vanilla',
    motd: decodeMotdFromProperties(server.motd || '', server.server_type),
    port: String(server.port),
    port_secondary: server.port_secondary != null ? String(server.port_secondary) : '',
    max_memory: server.max_memory,
    min_memory: server.min_memory,
    jvm_args: server.jvm_args,
    launch_file: server.launch_file || server.jar_file || '',
    java_version: server.java_version || '',
    memory_max_mb: server.memory_max_mb != null ? String(server.memory_max_mb) : '',
    cpu_quota_percent: server.cpu_quota_percent != null ? String(server.cpu_quota_percent) : '',
    auto_start_on_boot: Boolean(server.auto_start_on_boot),
    auto_restart_on_crash: Boolean(server.auto_restart_on_crash ?? server.auto_restart),
    max_crash_restarts: server.max_crash_restarts ?? 3,
    crash_restart_delay_sec: server.crash_restart_delay_sec ?? 10,
    metrics_retention_days:
      server.metrics_retention_days != null ? String(server.metrics_retention_days) : '',
    maintenance_mode: Boolean(server.maintenance_mode),
    discord_bot_token: '',
    discord_bot_token_mode: server.discord_bot_credential_id ? 'credential' : 'direct',
    discord_bot_credential_id: server.discord_bot_credential_id || '',
    clear_discord_bot_token: false,
    discord_channel_id: server.discord_channel_id || '',
    discord_webhook_url: server.discord_webhook_url || '',
    discord_auto_start_mode: server.discord_auto_start_mode || 'backend_boot',
    discord_chat_relay_enabled: server.discord_chat_relay_enabled ?? true,
    discord_allowed_role_ids: server.discord_allowed_role_ids || '',
    discord_config: createDefaultServerDiscordConfig(server.discord_config),
    dynmap_url: server.dynmap_url || '',
    rcon_enabled: Boolean(extServer.rcon_enabled),
    rcon_port: extServer.rcon_port != null ? String(extServer.rcon_port) : '',
  }
}

function hasFieldDiff(
  form: ServerSettingsForm,
  baseline: ServerSettingsForm,
  fields: (keyof ServerSettingsForm)[],
): boolean {
  return fields.some((key) => {
    const a = form[key]
    const b = baseline[key]
    if (typeof a === 'object' || typeof b === 'object') {
      return JSON.stringify(a) !== JSON.stringify(b)
    }
    return a !== b
  })
}

export function computeDirtyMap(
  form: ServerSettingsForm | null,
  baseline: ServerSettingsForm | null,
  propertiesDirty: boolean,
): ServerSettingsDirtyMap {
  if (!form || !baseline) {
    return {
      general: false,
      runtime: false,
      properties: propertiesDirty,
      world: false,
      integrations: false,
      maintenance: false,
    }
  }
  return {
    general: hasFieldDiff(form, baseline, TAB_FIELDS.general),
    runtime: hasFieldDiff(form, baseline, TAB_FIELDS.runtime),
    properties: propertiesDirty,
    world: false,
    integrations: hasFieldDiff(form, baseline, TAB_FIELDS.integrations),
    maintenance: hasFieldDiff(form, baseline, TAB_FIELDS.maintenance),
  }
}

/**
 * EN: Apply saved server fields ONLY for the specified tab so unsaved edits in other tabs remain untouched.
 * JA: 指定タブの項目のみサーバー応答値で同期し、他タブで入力中の未保存変更を保持する。
 */
export function mergeTabFromServer(
  currentForm: ServerSettingsForm,
  updatedServer: MinecraftServer,
  tabId: SaveableTabId,
): ServerSettingsForm {
  const fresh = createInitialServerSettingsForm(updatedServer)
  const next = { ...currentForm }
  for (const field of TAB_FIELDS[tabId]) {
    ;(next as Record<string, unknown>)[field] = fresh[field]
  }
  return next
}

/**
 * EN: Revert only the specified tab's fields back to the latest saved baseline.
 * JA: 指定タブの入力フィールドのみ保存済みの基準値へ戻す。
 */
export function resetTabToBaseline(
  currentForm: ServerSettingsForm,
  baseline: ServerSettingsForm,
  tabId: SaveableTabId,
): ServerSettingsForm {
  const next = { ...currentForm }
  for (const field of TAB_FIELDS[tabId]) {
    ;(next as Record<string, unknown>)[field] = baseline[field]
  }
  return next
}

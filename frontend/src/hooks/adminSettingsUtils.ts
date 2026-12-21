// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared interfaces and pure dirty-key diff helpers for system administration settings.
 * JA: 管理者設定の状態型定義、既定値、および変更キーのみを抽出する純粋ヘルパー。
 */

export interface AdminSettingsValues {
  timezone: string
  language: string
  backup_max_count: string
  metrics_interval_seconds: string
  metrics_console_probe_interval_seconds: string
  metrics_player_probe_mode: string
  auto_restart_on_crash: string
  metrics_jmx_enabled: string
  metrics_jmx_url: string
}

export interface EnvEntry {
  key: string
  value: string
  is_set: boolean
  masked: boolean
}

export interface SftpStatusInfo {
  running: boolean
  enabled?: boolean
  host: string
  port: number
  host_keys_loaded: boolean
  last_error: string | null
  started_at: string | null
}

export interface OAuthClientInfo {
  provider: string
  client_id: string
  has_client_secret: boolean
  updated_at: string | null
}

export const DEFAULT_ADMIN_SETTINGS: AdminSettingsValues = {
  timezone: 'UTC',
  language: 'ja_JP',
  backup_max_count: '10',
  metrics_interval_seconds: '10',
  metrics_console_probe_interval_seconds: '60',
  metrics_player_probe_mode: 'auto',
  auto_restart_on_crash: 'true',
  metrics_jmx_enabled: 'false',
  metrics_jmx_url: '',
}

export const ADMIN_SETTING_KEYS = Object.keys(DEFAULT_ADMIN_SETTINGS) as (keyof AdminSettingsValues)[]

export function computeSettingsDiff(
  current: AdminSettingsValues,
  baseline: AdminSettingsValues,
): Partial<AdminSettingsValues> {
  const patch: Partial<AdminSettingsValues> = {}
  for (const key of ADMIN_SETTING_KEYS) {
    if (current[key] !== baseline[key]) patch[key] = current[key]
  }
  return patch
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Human-readable i18n formatters and beginner scenario presets for automation dry-run traces.
 * JA: オートメーション・ドライラン診断トレースの i18n 整形ヘルパーおよび初心者向けシナリオプリセット。
 */

import type { MockServerStatus } from '@/hooks/useAutomationDryRun'
import { RECENT_EVENT_CATEGORY } from '@/lib/automation'

export type TranslateFn = (key: string, params?: Record<string, string | number>) => string

export interface DryRunScenarioPreset {
  id: 'idle_night' | 'active_players' | 'maintenance_mode'
  labelKey: string
  mockServerStatus: MockServerStatus
  mockPlayerCount: string
  mockTps: string
  mockMaintenanceMode: '' | 'true' | 'false'
  hour: number
  minute: number
}

export const DRY_RUN_SCENARIO_PRESETS: DryRunScenarioPreset[] = [
  { id: 'idle_night', labelKey: 'automation.test_console.preset_idle_night', mockServerStatus: 'running', mockPlayerCount: '0', mockTps: '20', mockMaintenanceMode: 'false', hour: 3, minute: 0 },
  { id: 'active_players', labelKey: 'automation.test_console.preset_active_players', mockServerStatus: 'running', mockPlayerCount: '6', mockTps: '19.5', mockMaintenanceMode: 'false', hour: 21, minute: 0 },
  { id: 'maintenance_mode', labelKey: 'automation.test_console.preset_maintenance_mode', mockServerStatus: 'stopped', mockPlayerCount: '0', mockTps: '', mockMaintenanceMode: 'true', hour: 4, minute: 0 },
]

/**
 * EN: Format today's local wall-clock time at hour/minute as HTML datetime-local string.
 * JA: 本日のローカル時刻を指定時分で datetime-local 形式 (YYYY-MM-DDTHH:mm) に整形する。
 */
export function buildPresetLocalDatetime(hour: number, minute: number): string {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(hour)}:${pad(minute)}`
}

function tryTranslate(t: TranslateFn, key: string, params?: Record<string, string | number>): string | null {
  const res = t(key, params)
  return res && res !== key ? res : null
}

const STEP_EXACT_MESSAGES = new Set([
  'server_id_required', 'already_running_simulated', 'simulated_server_start',
  'already_stopped_simulated', 'simulated_server_stop', 'simulated_server_restart',
  'simulated_server_kill', 'empty_command', 'server_not_running_simulated',
  'simulated_command_dispatch', 'notify_title_required', 'notify_body_required',
  'simulated_notify_no_db_write', 'url_required', 'simulated_http_no_network',
  'discord_credential_unavailable', 'simulated_discord_no_network',
  'backup_profile_or_server_missing', 'backup_profile_not_found', 'simulated_backup_no_io',
  'source_server_not_found', 'simulated_clone_no_io', 'target_profile_id_required',
  'target_profile_not_found', 'simulated_enable_profile_no_db_write',
  'simulated_disable_profile_no_db_write', 'simulated_trigger_profile_no_db_write',
  'empty_script', 'simulated_os_reboot_intercepted', 'simulated_os_shutdown_intercepted',
  'simulated_script_no_subprocess',
  'simulated_group_start', 'simulated_group_stop', 'simulated_group_restart',
  'group_nothing_to_start', 'group_nothing_to_stop',
])

const COND_PREFIX_MAP: Array<[string, string]> = [
  ['event_not_occurred:', 'automation.test_console.reason_cond.event_not_occurred'],
  ['event_occurred:', 'automation.test_console.reason_cond.event_occurred'],
  ['edge_not_triggered:', 'automation.test_console.reason_cond.edge_not_triggered'],
  ['debouncing:', 'automation.test_console.reason_cond.debouncing'],
  ['unsupported_dep:', 'automation.test_console.reason_cond.unsupported_dep'],
  ['server_not_running:', 'automation.test_console.reason_cond.server_not_running'],
  ['missing_metric:', 'automation.test_console.reason_cond.missing_metric'],
  ['unsupported_condition:', 'automation.test_console.reason_cond.unsupported_condition'],
  ['leaf_error:', 'automation.test_console.reason_cond.leaf_error'],
]

export function formatConditionReason(reason: string, t: TranslateFn): string {
  if (reason === 'event_not_occurred' || reason === 'event_filter_mismatch') {
    return tryTranslate(t, `automation.test_console.reason_cond.${reason}`) || reason
  }
  for (const [prefix, key] of COND_PREFIX_MAP) {
    if (reason.startsWith(prefix)) {
      const detail = reason.slice(prefix.length)
      return tryTranslate(t, key, { target: detail, detail }) || reason
    }
  }
  return reason
}

export function formatServerStatus(status: string, t: TranslateFn): string {
  if (!status) return '-'
  return tryTranslate(t, `automation.test_console.status_${status}`) || status
}

export const formatOsPowerState = (state: string, t: TranslateFn) =>
  tryTranslate(t, `automation.test_console.os_state.${state || 'online'}`) || state || 'online'

export function formatConditionLeafKind(category: string, kind: string, t: TranslateFn): string {
  const key = category === RECENT_EVENT_CATEGORY ? `automation.event.${kind}` : `automation.cond.${category}.${kind}`
  return tryTranslate(t, key) || `${category}.${kind}`
}

export const formatTaskTypeLabel = (taskType: string, t: TranslateFn) =>
  tryTranslate(t, `automation.task_label.${taskType}`) || taskType

export const formatStepStatus = (status: string, t: TranslateFn) =>
  tryTranslate(t, `automation.test_console.step_status.${status}`) || status

export function formatStepMessage(message: string, t: TranslateFn): string {
  if (!message) return '-'
  if (STEP_EXACT_MESSAGES.has(message)) {
    return tryTranslate(t, `automation.test_console.step_msg.${message}`) || message
  }
  if (message.startsWith('simulated_wait:')) {
    const [, mode = '', secs = '0'] = message.split(':')
    return tryTranslate(t, 'automation.test_console.step_msg.simulated_wait', { mode, seconds: secs.replace(/s$/, '') }) || message
  }
  if (message.startsWith('wait_skipped:')) {
    const [, mode = '', ...rest] = message.split(':')
    return tryTranslate(t, 'automation.test_console.step_msg.wait_skipped', { mode, reason: rest.join(':') }) || message
  }
  if (message.startsWith('ssrf_rejected:')) {
    return tryTranslate(t, 'automation.test_console.step_msg.ssrf_rejected', { detail: message.slice(14) }) || message
  }
  if (message.startsWith('invalid_script:')) {
    return tryTranslate(t, 'automation.test_console.step_msg.invalid_script', { detail: message.slice(15) }) || message
  }
  if (message.startsWith('simulated:')) {
    return tryTranslate(t, 'automation.test_console.step_msg.simulated_generic', {
      task: formatTaskTypeLabel(message.slice(10), t),
    }) || message
  }
  return message
}

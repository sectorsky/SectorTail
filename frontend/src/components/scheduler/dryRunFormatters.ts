// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Human-readable i18n formatters and beginner scenario presets for scheduler dry-run traces.
 * JA: スケジューラー・ドライラン診断トレースの i18n 整形ヘルパーおよび初心者向けシナリオプリセット。
 */

import type { MockServerStatus } from '@/hooks/useSchedulerDryRun'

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
  { id: 'idle_night', labelKey: 'scheduler.test_console.preset_idle_night', mockServerStatus: 'running', mockPlayerCount: '0', mockTps: '20', mockMaintenanceMode: 'false', hour: 3, minute: 0 },
  { id: 'active_players', labelKey: 'scheduler.test_console.preset_active_players', mockServerStatus: 'running', mockPlayerCount: '6', mockTps: '19.5', mockMaintenanceMode: 'false', hour: 21, minute: 0 },
  { id: 'maintenance_mode', labelKey: 'scheduler.test_console.preset_maintenance_mode', mockServerStatus: 'stopped', mockPlayerCount: '0', mockTps: '', mockMaintenanceMode: 'true', hour: 4, minute: 0 },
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

const SCHEDULE_KEYS: Record<string, string> = {
  '': 'scheduler.test_console.reason_schedule.ok',
  ok: 'scheduler.test_console.reason_schedule.ok',
  before_start_at: 'scheduler.test_console.reason_schedule.before_start_at',
  after_end_at: 'scheduler.test_console.reason_schedule.after_end_at',
  outside_time_window: 'scheduler.test_console.reason_schedule.outside_time_window',
}

const GLOBAL_KEYS: Record<string, string> = {
  '': 'scheduler.test_console.reason_global.ok',
  ok: 'scheduler.test_console.reason_global.ok',
  max_runs_reached: 'scheduler.test_console.reason_global.max_runs_reached',
  exclusive_group_busy: 'scheduler.test_console.reason_global.exclusive_group_busy',
}

const GUARD_KEYS: Record<string, string> = {
  skip_not_running: 'scheduler.test_console.reason_guard.skip_not_running',
  skip_not_stopped: 'scheduler.test_console.reason_guard.skip_not_stopped',
  skip_not_empty: 'scheduler.test_console.reason_guard.skip_not_empty',
  skip_not_healthy: 'scheduler.test_console.reason_guard.skip_not_healthy',
  skip_not_unhealthy: 'scheduler.test_console.reason_guard.skip_not_unhealthy',
  skip_not_maintenance: 'scheduler.test_console.reason_guard.skip_not_maintenance',
  cooldown_active: 'scheduler.test_console.reason_guard.cooldown_active',
  no_matching_target_servers: 'scheduler.test_console.reason_guard.no_matching_target_servers',
  skip_no_include_tag: 'scheduler.test_console.reason_guard.skip_no_include_tag',
  skip_excluded_tag: 'scheduler.test_console.reason_guard.skip_excluded_tag',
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
])

const COND_PREFIX_MAP: Array<[string, string]> = [
  ['leaf_cooldown:', 'scheduler.test_console.reason_cond.leaf_cooldown'],
  ['edge_not_triggered:', 'scheduler.test_console.reason_cond.edge_not_triggered'],
  ['debouncing:', 'scheduler.test_console.reason_cond.debouncing'],
  ['unsupported_dep:', 'scheduler.test_console.reason_cond.unsupported_dep'],
  ['obsolete_condition:', 'scheduler.test_console.reason_cond.obsolete_condition'],
  ['server_not_running:', 'scheduler.test_console.reason_cond.server_not_running'],
  ['missing_metric:', 'scheduler.test_console.reason_cond.missing_metric'],
  ['unsupported_condition:', 'scheduler.test_console.reason_cond.unsupported_condition'],
  ['bad_regex:', 'scheduler.test_console.reason_cond.bad_regex'],
  ['leaf_error:', 'scheduler.test_console.reason_cond.leaf_error'],
]

export const formatScheduleReason = (r: string, t: TranslateFn) =>
  (SCHEDULE_KEYS[r] && tryTranslate(t, SCHEDULE_KEYS[r])) || r || '-'

export const formatGlobalControlReason = (r: string, t: TranslateFn) =>
  (GLOBAL_KEYS[r] && tryTranslate(t, GLOBAL_KEYS[r])) || r || '-'

export const formatGuardReason = (r: string, t: TranslateFn) =>
  (GUARD_KEYS[r] && tryTranslate(t, GUARD_KEYS[r])) || r

export function formatConditionReason(reason: string, t: TranslateFn): string {
  if (reason === 'no_recent_logs') {
    return tryTranslate(t, 'scheduler.test_console.reason_cond.no_recent_logs') || reason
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
  return tryTranslate(t, `scheduler.test_console.status_${status}`) || status
}

export const formatOsPowerState = (state: string, t: TranslateFn) =>
  tryTranslate(t, `scheduler.test_console.os_state.${state || 'online'}`) || state || 'online'

export function formatConditionLeafKind(category: string, kind: string, t: TranslateFn): string {
  return (
    tryTranslate(t, `scheduler.cond_leaf.${kind}`) ||
    tryTranslate(t, `scheduler.cond.${category}.${kind}`) ||
    `${category}.${kind}`
  )
}

export const formatTaskTypeLabel = (taskType: string, t: TranslateFn) =>
  tryTranslate(t, `scheduler.task_label.${taskType}`) || taskType

export const formatStepStatus = (status: string, t: TranslateFn) =>
  tryTranslate(t, `scheduler.test_console.step_status.${status}`) || status

export function formatStepMessage(message: string, t: TranslateFn): string {
  if (!message) return '-'
  if (STEP_EXACT_MESSAGES.has(message)) {
    return tryTranslate(t, `scheduler.test_console.step_msg.${message}`) || message
  }
  if (message.startsWith('simulated_wait:')) {
    const [, mode = '', secs = '0'] = message.split(':')
    return tryTranslate(t, 'scheduler.test_console.step_msg.simulated_wait', { mode, seconds: secs.replace(/s$/, '') }) || message
  }
  if (message.startsWith('wait_skipped:')) {
    const [, mode = '', ...rest] = message.split(':')
    return tryTranslate(t, 'scheduler.test_console.step_msg.wait_skipped', { mode, reason: rest.join(':') }) || message
  }
  if (message.startsWith('ssrf_rejected:')) {
    return tryTranslate(t, 'scheduler.test_console.step_msg.ssrf_rejected', { detail: message.slice(14) }) || message
  }
  if (message.startsWith('invalid_script:')) {
    return tryTranslate(t, 'scheduler.test_console.step_msg.invalid_script', { detail: message.slice(15) }) || message
  }
  if (message.startsWith('simulated:')) {
    return tryTranslate(t, 'scheduler.test_console.step_msg.simulated_generic', {
      task: formatTaskTypeLabel(message.slice(10), t),
    }) || message
  }
  return message
}

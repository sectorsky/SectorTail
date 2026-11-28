'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Semantic vector icon mappings for audit actions and analytics telemetry panels.
 * JA: 監査ログアクションおよびテレメトリ分析カード用の意味ベースベクターアイコンマッピング。
 */

import { YumekawaIcon, type YumekawaIconName, type YumekawaTone } from './YumekawaIcon'

interface IconSpec {
  name: YumekawaIconName
  tone: YumekawaTone
}

const AUDIT_ACTION_ICON_MAP: Record<string, IconSpec> = {
  login: { name: 'lock', tone: 'blue' },
  logout: { name: 'unlock', tone: 'neutral' },
  mfa_setup_dismissed_change: { name: 'shield', tone: 'purple' },
  server_create: { name: 'plus', tone: 'green' },
  server_delete: { name: 'trash', tone: 'danger' },
  server_start: { name: 'play', tone: 'green' },
  server_stop: { name: 'stop', tone: 'pink' },
  server_restart: { name: 'refresh', tone: 'blue' },
  server_force_kill: { name: 'kill', tone: 'danger' },
  server_update: { name: 'edit', tone: 'blue' },
  server_reorder: { name: 'edit', tone: 'purple' },
  backup_create: { name: 'memory', tone: 'blue' },
  backup_restore: { name: 'refresh', tone: 'green' },
  user_create: { name: 'user', tone: 'green' },
  user_update: { name: 'edit', tone: 'blue' },
  user_delete: { name: 'trash', tone: 'danger' },
  user_password_reset: { name: 'key', tone: 'yellow' },
  user_password_change: { name: 'key', tone: 'blue' },
  user_roles_update: { name: 'shield', tone: 'purple' },
  user_permission_grant_upsert: { name: 'plus', tone: 'green' },
  user_permission_grant_delete: { name: 'minus', tone: 'danger' },
  role_create: { name: 'shield', tone: 'green' },
  role_update: { name: 'edit', tone: 'blue' },
  role_delete: { name: 'trash', tone: 'danger' },
  role_server_scope_update: { name: 'globe', tone: 'blue' },
  auth_login_failed: { name: 'lock', tone: 'danger' },
  auth_login_locked: { name: 'lock', tone: 'danger' },
  auth_login_mfa_failed: { name: 'shield', tone: 'danger' },
  auth_reauth_success: { name: 'check', tone: 'green' },
  auth_reauth_failed: { name: 'x', tone: 'danger' },
  mfa_enable: { name: 'shield', tone: 'green' },
  mfa_disable: { name: 'shield', tone: 'yellow' },
  user_disable: { name: 'ban', tone: 'danger' },
  user_enable: { name: 'check', tone: 'green' },
  user_role_change: { name: 'refresh', tone: 'purple' },
  user_permission_level_change: { name: 'chart', tone: 'purple' },
  grant_expire: { name: 'clock', tone: 'yellow' },
  session_revoke: { name: 'phone_off', tone: 'pink' },
  session_revoke_others: { name: 'phone_off', tone: 'pink' },
  session_invalidate_all: { name: 'phone_off', tone: 'danger' },
  mfa_policy_change: { name: 'shield', tone: 'purple' },
  mfa_force_reset: { name: 'shield', tone: 'danger' },
  session_admin_revoke: { name: 'phone_off', tone: 'danger' },
  security_permission_changed: { name: 'lock', tone: 'yellow' },
  security_high_risk_operation: { name: 'warning', tone: 'danger' },
  security_grant_expiring: { name: 'clock', tone: 'yellow' },
  security_grant_expired: { name: 'hourglass', tone: 'danger' },
  security_sessions_revoked: { name: 'phone_off', tone: 'pink' },
  transfer_start: { name: 'refresh', tone: 'blue' },
  transfer_completed: { name: 'check', tone: 'green' },
  transfer_partial: { name: 'warning', tone: 'yellow' },
  transfer_failed: { name: 'x', tone: 'danger' },
}

/**
 * EN: Render a Yumekawa vector icon matched to an audit log action identifier.
 * JA: 監査ログのアクション識別子に対応する Yumekawa ベクターアイコンを描画します。
 */
export function AuditActionIcon({ action, size = 15 }: { action: string; size?: number }) {
  const norm = action.replace(/\./g, '_')
  const spec = AUDIT_ACTION_ICON_MAP[norm] ?? { name: 'info', tone: 'neutral' }
  return <YumekawaIcon name={spec.name} tone={spec.tone} size={size} />
}

const ANALYTICS_ICON_MAP: Record<string, IconSpec> = {
  'analytics.cpu': { name: 'cpu', tone: 'blue' },
  'analytics.memory': { name: 'memory', tone: 'pink' },
  'analytics.players': { name: 'users', tone: 'purple' },
  'analytics.tps': { name: 'clock', tone: 'green' },
  'analytics.tps_short': { name: 'clock', tone: 'green' },
  'analytics.mspt': { name: 'hourglass', tone: 'yellow' },
  'analytics.mspt_short': { name: 'hourglass', tone: 'yellow' },
  'analytics.tick_lag': { name: 'warning', tone: 'yellow' },
  'analytics.host_cpu': { name: 'cpu', tone: 'blue' },
  'analytics.host_memory': { name: 'cpu', tone: 'purple' },
  'analytics.disk_used': { name: 'disk', tone: 'yellow' },
  'analytics.dq_title': { name: 'chart', tone: 'blue' },
  'analytics.uptime_title': { name: 'clock', tone: 'green' },
  'analytics.jvm_heap_title': { name: 'cpu', tone: 'purple' },
  'analytics.jvm_gc_title': { name: 'refresh', tone: 'yellow' },
  'analytics.world_advanced_title': { name: 'package', tone: 'green' },
  'analytics.heatmap_title': { name: 'heatmap', tone: 'pink' },
  'analytics.summary_title': { name: 'chart', tone: 'blue' },
  'analytics.compare_title': { name: 'compare', tone: 'blue' },
}

/**
 * EN: Render a Yumekawa vector icon matched to an analytics metric or panel i18n key.
 * JA: アナリティクス指標またはパネルキーに対応する Yumekawa ベクターアイコンを描画します。
 */
export function MetricFieldIcon({ i18nKey, size = 15 }: { i18nKey: string; size?: number }) {
  const spec = ANALYTICS_ICON_MAP[i18nKey] ?? { name: 'chart', tone: 'blue' }
  return <YumekawaIcon name={spec.name} tone={spec.tone} size={size} />
}

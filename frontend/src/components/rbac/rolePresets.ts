// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Beginner-friendly role permission presets mapped strictly to canonical backend permission keys.
 * JA: 初心者でも直感的にロールを構築できるよう、正規のバックエンド権限キーのみで構成されたテンプレート定義。
 */

/**
 * EN: Preset descriptor rendered as a quick-fill button inside role creation dialogs.
 * JA: ロール作成ダイアログ内でワンクリック適用できるプリセット定義。
 */
export interface RolePreset {
  id: 'viewer' | 'moderator' | 'operator' | 'backup_admin'
  labelKey: string
  descriptionKey: string
  permissions: string[]
}

const VIEWER_PERMS = [
  'menu.dashboard.read',
  'menu.servers.read',
  'menu.metrics.read',
  'server.read',
  'server.lifecycle.read',
  'server.console.read',
  'server.player.read',
  'server.metrics.read',
]

const MODERATOR_PERMS = [
  ...VIEWER_PERMS,
  'server.console.write',
  'server.player.kick',
  'server.player.ban',
  'server.player.whitelist',
]

const OPERATOR_PERMS = [
  ...MODERATOR_PERMS,
  'menu.files.read',
  'menu.mods.read',
  'menu.automation.read',
  'server.update',
  'server.lifecycle.start',
  'server.lifecycle.stop',
  'server.lifecycle.restart',
  'server.file.read',
  'server.file.write',
  'server.backup.read',
  'server.backup.create',
  'server.automation.read',
  'server.automation.write',
  'server.automation.execute',
  'server.settings.read',
  'server.settings.write',
]

const BACKUP_ADMIN_PERMS = [
  'menu.dashboard.read',
  'menu.servers.read',
  'server.read',
  'server.lifecycle.read',
  'server.backup.read',
  'server.backup.create',
  'server.backup.delete',
  'server.backup.restore',
]

/**
 * EN: Built-in role presets ordered from least privileged to operational roles.
 * JA: 最小権限から運用担当者向けまで段階的に並ぶ組み込みロールプリセット一覧。
 */
export const ROLE_PRESETS: RolePreset[] = [
  {
    id: 'viewer',
    labelKey: 'roles.preset_viewer_title',
    descriptionKey: 'roles.preset_viewer_desc',
    permissions: VIEWER_PERMS,
  },
  {
    id: 'moderator',
    labelKey: 'roles.preset_moderator_title',
    descriptionKey: 'roles.preset_moderator_desc',
    permissions: MODERATOR_PERMS,
  },
  {
    id: 'operator',
    labelKey: 'roles.preset_operator_title',
    descriptionKey: 'roles.preset_operator_desc',
    permissions: OPERATOR_PERMS,
  },
  {
    id: 'backup_admin',
    labelKey: 'roles.preset_backup_title',
    descriptionKey: 'roles.preset_backup_desc',
    permissions: BACKUP_ADMIN_PERMS,
  },
]

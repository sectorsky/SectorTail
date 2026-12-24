// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sets up automatic backups in one step by creating a backup profile and the automation that runs it. Both are
 *     ordinary entries, so everything about them can be changed later on the backup and automation pages.
 * JA: バックアップ設定と、それを実行するオートメーションを作り、自動バックアップを 1 回の操作で始められるようにする。
 *     どちらも通常の項目として作るため、あとからバックアップやオートメーションの画面ですべて変更できる。
 */
import { buildFormStateFromTemplate, type AutomationTemplateId } from '@/components/automation/automationTemplates'
import { automationApi, backupApi } from '@/lib/api'
import { serializeTaskArray, type Automation, type AutomationPayload } from '@/lib/automation'
import { isProxyServerType } from '@/lib/serverTypes'
import type { BackupProfile } from '@/types'

/** EN: Every night at 4:00, or once playing has ended. JA: 毎晩 4 時か、遊び終わったとき。 */
export type AutoBackupMode = 'nightly' | 'after_play'

export const AUTO_BACKUP_GENERATIONS = 7
const BACKUP_TASK = 'backup_run_profile'
const TEMPLATES: Record<AutoBackupMode, AutomationTemplateId> = { nightly: 'nightly_backup', after_play: 'after_play_backup' }

type Translate = (key: string, params?: Record<string, string | number>) => string

/**
 * EN: Proxies hold no world, so "after playing" has nothing to save there.
 * JA: プロキシはワールドを持たないため、「遊び終わったら保存」の対象がない。
 */
export function supportsAfterPlayBackup(serverType: string | undefined): boolean {
  return !isProxyServerType(serverType)
}

export function buildAutoBackupPayload(serverId: string, profileId: string, mode: AutoBackupMode, t: Translate): AutomationPayload {
  const form = buildFormStateFromTemplate(TEMPLATES[mode], {
    t,
    type: mode === 'nightly' ? 'schedule' : 'event',
    serverId,
    servers: [{ id: serverId }],
    backupProfiles: [{ id: profileId, server_id: serverId }],
  })
  return {
    name: form.name,
    ...form.definition,
    tasks: serializeTaskArray(form.tasks),
    is_enabled: true,
    notification_center_mode: 'on_error',
  }
}

/**
 * EN: Basic settings that cover the whole server folder. A new server has no world yet, so listing the folders that
 *     exist now would leave the world out later.
 * JA: サーバーのフォルダ全体を対象にした基本の設定。作成直後のサーバーにはまだワールドがなく、いま存在するフォルダだけを
 *     指定すると、あとでできるワールドが対象から漏れるため。
 */
export async function createBasicBackupProfile(serverId: string, t: Translate): Promise<BackupProfile> {
  return (await backupApi.createProfile(serverId, { name: t('care.backup_profile_name'), max_keep_count: AUTO_BACKUP_GENERATIONS })).data
}

export async function setUpAutoBackup(serverId: string, mode: AutoBackupMode, t: Translate): Promise<void> {
  const existing = (await backupApi.listProfiles(serverId)).data as BackupProfile[]
  const profile = existing[0] ?? (await createBasicBackupProfile(serverId, t))
  await automationApi.create(buildAutoBackupPayload(serverId, profile.id, mode, t), serverId)
}

/**
 * EN: Enabled automations that back up this server, whichever screen they were created on.
 * JA: 作成した画面にかかわらず、このサーバーをバックアップする有効なオートメーション。
 */
export function findAutoBackups(automations: Automation[], serverId: string): Automation[] {
  return automations.filter((automation) => automation.is_enabled && automation.tasks.some((task) =>
    task.task_type === BACKUP_TASK
    && task.enabled !== false
    && (automation.server_id ?? task.server_id ?? task.params?.server_id) === serverId))
}

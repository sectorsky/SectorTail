// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Backup operations of one server. Each one reports its own result and refreshes the list.
 * JA: 1 つのサーバーのバックアップ操作をまとめたフック。結果の通知と一覧の更新も行う。
 */
import { useCallback, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import type { RestoreRequest } from '@/lib/restoreSource'
import { extractErrorMessage } from '@/lib/utils'
import type { Backup, BackupProfile } from '@/types'

export type BackupAction = 'run' | 'recommended' | 'upload' | 'delete' | 'delete_profile'

interface Options {
  serverId: string
  reload: () => void
  startPolling: () => void
}

/** EN: Shows the new task in the notification area right away. JA: 始めた処理を、通知の一覧にすぐ表示する。 */
function announceTask() {
  window.dispatchEvent(new CustomEvent('task-started'))
  refreshNotificationsNow()
}

function saveBlob(data: BlobPart, fileName: string) {
  const url = URL.createObjectURL(new Blob([data]))
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

/** EN: A failed download carries its JSON error inside a blob. JA: ダウンロードに失敗した場合、エラーの JSON は Blob の中に入っている。 */
async function unwrapBlobError(error: any): Promise<unknown> {
  if (!(error?.response?.data instanceof Blob)) return error
  try {
    return { ...error, response: { ...error.response, data: JSON.parse(await error.response.data.text()) } }
  } catch {
    return error
  }
}

export function useBackupActions({ serverId, reload, startPolling }: Options) {
  const { t } = useI18n()
  const [busy, setBusy] = useState<BackupAction | null>(null)
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null)

  /** EN: Returns whether the work succeeded, so callers can close their dialog. JA: 成功したかを返し、呼び出し側がダイアログを閉じられるようにする。 */
  const perform = async (action: BackupAction | null, work: () => Promise<void>, errorKey = 'common.error'): Promise<boolean> => {
    setBusy(action)
    try {
      await work()
      return true
    } catch (error) {
      if (!isReauthCancelled(error)) toast.error(extractErrorMessage(error, t(errorKey), t))
      return false
    } finally {
      setBusy(null)
    }
  }

  const run = (resolveId: () => Promise<string>) => perform('run', async () => {
    await backupApi.runProfile(serverId, await resolveId())
    announceTask()
    startPolling()
    toast.success(t('backup.create_success'))
    reload()
  }, 'backup.create_error')

  const saveProfile = (profile: BackupProfile | null, data: unknown) => perform(null, async () => {
    if (profile) await backupApi.updateProfile(serverId, profile.id, data)
    else await backupApi.createProfile(serverId, data)
    toast.success(t('common.success'))
    reload()
  })

  const createRecommended = () => perform('recommended', async () => {
    // EN: Ask the server which paths exist, so the settings never point at missing files. JA: 実在するファイルだけを対象にするため、サーバーに確認する。
    const targets = await backupApi.recommendedTargets(serverId)
      .then(({ data }) => (Array.isArray(data?.targets) ? data.targets.filter((item: unknown) => typeof item === 'string' && item.trim()) : []))
      .catch((error) => {
        logger.warn('[backup] recommended targets unavailable, saving everything', error)
        return []
      })
    await backupApi.createProfile(serverId, {
      name: t('backup.recommended_profile_default_name'),
      target_include: JSON.stringify(targets),
      target_exclude: '[]',
      max_keep_count: 7,
      max_keep_bytes: 0,
      max_keep_days: 0,
      format: 'zip',
      compression_mode: 'preset',
      compression_preset: 'medium',
      compression_level: 6,
    })
    toast.success(t('backup.recommended_profile_created'))
    reload()
  })

  const removeProfile = (profile: BackupProfile) => perform('delete_profile', async () => {
    await backupApi.deleteProfile(serverId, profile.id)
    toast.success(t('common.success'))
    reload()
  })

  const upload = (file: File) => perform('upload', async () => {
    const { data } = await backupApi.upload(serverId, file)
    announceTask()
    toast.success(t(data?.notification_id ? 'notifications.upload_success' : 'common.success'))
    reload()
  }, 'notifications.upload_failed')

  const remove = (backup: Backup, deleteRemote: boolean) => perform('delete', async () => {
    await backupApi.delete(serverId, backup.path, deleteRemote)
    toast.success(t('backup.delete_success'))
    reload()
  })

  const download = async (backup: Backup, options: { decrypt?: boolean; password?: string } = {}): Promise<boolean> => {
    setDownloadingPath(backup.path)
    try {
      const { data } = await backupApi.downloadStream(serverId, backup.path, options)
      const name = backup.format ? `${backup.name}.${backup.format}` : backup.name
      saveBlob(data, backup.is_encrypted && !options.decrypt && !name.toLowerCase().endsWith('.enc') ? `${name}.enc` : name)
      toast.success(t('backup.download_started'))
      return true
    } catch (error) {
      toast.error(extractErrorMessage(await unwrapBlobError(error), t('backup.download_error'), t))
      return false
    } finally {
      setDownloadingPath(null)
    }
  }

  /** EN: Errors go to the dialog, which may have to ask about stopping the server. JA: サーバーを止めるかを確認する場合があるため、エラーはダイアログ側で扱う。 */
  const restore = async (request: RestoreRequest) => {
    await backupApi.restore(serverId, request.path, request.options, { profile_id: request.profile_id, source: request.source })
    toast.success(t('backup.restore_success'))
    announceTask()
  }

  /** EN: Looks up again where the backup exists, since the list skips that check. JA: 一覧では省いている、保存先にあるかの確認を行って最新の情報を返す。 */
  const locate = useCallback(async (backup: Backup): Promise<Backup> => {
    try {
      const { data } = await backupApi.list(serverId, { checkExistence: true })
      return (data?.backups || []).find((item: Backup) => (backup.id && item.id === backup.id) || item.path === backup.path) ?? backup
    } catch (error) {
      logger.warn('[backup] could not check where the backup exists', error)
      return backup
    }
  }, [serverId])

  return { busy, downloadingPath, run, saveProfile, createRecommended, removeProfile, upload, remove, download, restore, locate }
}

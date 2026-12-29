// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Backup operations of one server. Each one reports its own result and refreshes the list.
 * JA: 1 つのサーバーのバックアップ操作をまとめたフック。結果の通知と一覧の更新も行う。
 */
import { useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useFetchedBackup } from '@/hooks/useFetchedBackup'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isReauthCancelled } from '@/lib/reauth'
import { sourceBody, sourcesOf, type RestoreRequest } from '@/lib/restoreSource'
import { extractErrorMessage } from '@/lib/utils'
import type { Backup, BackupProfile } from '@/types'

export type BackupAction = 'run' | 'recommended' | 'upload' | 'delete' | 'delete_profile' | 'held'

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

/** EN: Hands the download to the browser, which writes it to disk as it arrives. JA: ダウンロードをブラウザに任せ、届いた分から順にディスクへ書かせる。 */
function startDownload(url: string) {
  const link = document.createElement('a')
  link.href = url
  link.download = ''
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

export function useBackupActions({ serverId, reload, startPolling }: Options) {
  const { t } = useI18n()
  const [busy, setBusy] = useState<BackupAction | null>(null)
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null)
  const { progress: fetching, fetchBackup } = useFetchedBackup(serverId)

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

  const saveProfile = (profile: BackupProfile | null, data: unknown, forgetConnections: string[]) => perform(null, async () => {
    if (profile) await backupApi.updateProfile(serverId, profile.id, data)
    else await backupApi.createProfile(serverId, data)
    for (const id of forgetConnections) await backupApi.deleteConnection(serverId, id)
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

  const removeProfile = (profile: BackupProfile, forgetConnections: boolean) => perform('delete_profile', async () => {
    await backupApi.deleteProfile(serverId, profile.id, forgetConnections)
    toast.success(t('common.success'))
    reload()
  })

  const resendHeld = (backup: Backup) => perform('held', async () => {
    await backupApi.resendHeld(serverId, backup.id ?? '')
    announceTask()
    startPolling()
    toast.success(t('backup.held_resend_started'))
  })

  const discardHeld = (backup: Backup) => perform('held', async () => {
    await backupApi.discardHeld(serverId, backup.id ?? '')
    toast.success(t('backup.held_discarded'))
    reload()
  })

  const upload = (file: File) => perform('upload', async () => {
    const { data } = await backupApi.upload(serverId, file)
    announceTask()
    toast.success(t(data?.notification_id ? 'notifications.upload_success' : 'common.success'))
    reload()
  }, 'notifications.upload_failed')

  /** EN: Returns the places that still have the backup, or null when the request failed. JA: まだバックアップが残っている場所を返す。要求自体に失敗した場合は null を返す。 */
  const remove = async (backup: Backup, deleteRemote: boolean, historyOnly = false): Promise<string[] | null> => {
    const result: { remaining: string[] | null } = { remaining: null }
    await perform('delete', async () => {
      const { data } = await backupApi.delete(serverId, { backup_id: backup.id, path: backup.path, delete_remote: deleteRemote })
      const remaining: string[] = data.remaining ?? []
      if (!data.success && remaining.length === 0) throw new Error('delete failed')
      if (data.success) toast.success(t(historyOnly ? 'backup.history_only_done' : 'backup.delete_success'))
      result.remaining = remaining
      reload()
    })
    return result.remaining
  }

  const download = async (backup: Backup, options: { decrypt?: boolean; password?: string } = {}): Promise<boolean> => {
    setDownloadingPath(backup.path)
    try {
      const sources = sourcesOf(backup)
      const isLocal = sources.some((source) => source.kind === 'local' && source.available !== false)
      const remote = isLocal ? undefined : sources.find((source) => source.kind !== 'local' && source.available !== false)
      if (remote) {
        toast(t('backup.download_fetching'))
        if (!(await fetchBackup(backup, remote))) return false
      }
      startDownload(await backupApi.downloadUrl(serverId, { ...sourceBody(backup, remote), decrypt: Boolean(options.decrypt), ...(options.password ? { password: options.password } : {}) }))
      toast.success(t('backup.download_started'))
      return true
    } catch (error) {
      logger.warn('[backup] download failed', error)
      toast.error(extractErrorMessage(error, t('backup.download_error'), t))
      return false
    } finally {
      setDownloadingPath(null)
    }
  }

  /** EN: Errors go to the dialog, which may have to ask about stopping the server. JA: サーバーを止めるかを確認する場合があるため、エラーはダイアログ側で扱う。 */
  const restore = async (request: RestoreRequest) => {
    await backupApi.restore(serverId, request)
    toast.success(t('backup.restore_success'))
    announceTask()
  }

  return { busy, downloadingPath, fetching, run, saveProfile, createRecommended, removeProfile, resendHeld, discardHeld, upload, remove, download, restore }
}

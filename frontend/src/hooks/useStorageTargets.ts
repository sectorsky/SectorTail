// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editing rules for the places backups are copied to: order, connection checks, and the chosen folder.
 * JA: バックアップのコピー先の編集を管理するフック。順番、接続の確認、選んだフォルダを扱う。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'
import { v4 as uuidv4 } from 'uuid'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi, backupDestApi } from '@/lib/api'
import { deriveAuthState, readCredentials, SECRET_MASK, stripMaskedSecrets, type OAuthVaultClientInfo } from '@/lib/authState'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'
import type { BackupStorageTarget } from '@/types'

export type TargetPatch = (id: string, patch?: Partial<BackupStorageTarget>, credentials?: Record<string, any>) => void

interface Options {
  value: BackupStorageTarget[]
  onChange: (targets: BackupStorageTarget[]) => void
  serverId: string
  profileId: string | null
}

const byPriority = (a: BackupStorageTarget, b: BackupStorageTarget) => a.priority - b.priority || a.name.localeCompare(b.name)

/** EN: Folder IDs belong to one drive, so a new folder clears the stored one. JA: フォルダ ID はドライブごとに異なるため、選び直したら古い ID を消す。 */
const folderReset = (target: BackupStorageTarget) =>
  target.storage_type === 'google_drive' || target.storage_type === 'onedrive' ? { folder_id: '' } : undefined

export function useStorageTargets({ value, onChange, serverId, profileId }: Options) {
  const { t } = useI18n()
  const [vaultClients, setVaultClients] = useState<OAuthVaultClientInfo[]>([])
  const [testingId, setTestingId] = useState<string | null>(null)
  const [uploadingId, setUploadingId] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    backupApi.listOAuthClients(serverId)
      .then((res) => { if (active) setVaultClients(res.data?.clients || []) })
      .catch(() => { if (active) setVaultClients([]) })
    return () => { active = false }
  }, [serverId])

  const targets = useMemo(() => value.map((target) => {
    const credentials = readCredentials(target)
    const path = target.remote_path || target.root_path_or_id || ''
    return { ...target, credentials, auth_state: deriveAuthState(target.storage_type, credentials, target.auth_state, path, target, vaultClients) }
  }).sort(byPriority), [value, vaultClients])

  const commit = useCallback((next: BackupStorageTarget[]) => {
    onChange([...next].sort(byPriority).map((target, index) => ({
      ...target,
      priority: index + 1,
      credentials_json: JSON.stringify(target.credentials || {}),
    })))
  }, [onChange])

  const patch: TargetPatch = useCallback((id, targetPatch = {}, credentials) => {
    commit(value.map((target) => (target.id === id ? { ...target, ...targetPatch, credentials: { ...readCredentials(target), ...credentials } } : target)))
  }, [commit, value])

  const add = () => commit([...value, {
    id: uuidv4(),
    name: t('backup.storage_target') + ` ${value.length + 1}`,
    storage_type: 'google_drive',
    remote_path: '',
    root_path_or_id: '',
    priority: value.length + 1,
    is_enabled: true,
    credentials: {},
    credentials_json: '{}',
    auth_state: 'not_configured',
    last_test_status: 'unknown',
  }])

  const remove = (id: string) => commit(value.filter((target) => target.id !== id))

  const move = (id: string, delta: -1 | 1) => {
    const from = targets.findIndex((target) => target.id === id)
    const to = from + delta
    if (from < 0 || to < 0 || to >= targets.length) return
    const next = [...targets]
    ;[next[from], next[to]] = [next[to], next[from]]
    commit(next.map((target, index) => ({ ...target, priority: index + 1 })))
    // EN: A destination that is not saved yet gets its order when the settings are saved.
    // JA: まだ保存していないコピー先の順番は、設定の保存時に決まる。
    if (profileId) void backupDestApi.reorder(serverId, profileId, next.map((target) => target.id)).catch(() => undefined)
  }

  const setPath = (target: BackupStorageTarget, path: string) => patch(target.id, { remote_path: path, root_path_or_id: path }, folderReset(target))

  const chooseFolder = (target: BackupStorageTarget, path: string, displayPath = '') => {
    patch(target.id, { remote_path: path, root_path_or_id: path, root_display_path: displayPath }, folderReset(target))
    if (profileId) void backupDestApi.selectRoot(serverId, profileId, target.id, { remote_path: path, display_path: displayPath }).catch(() => undefined)
    toast.success(t('backup.destination.rootUpdated'))
  }

  const requestTest = async (target: BackupStorageTarget) => {
    const credentials = readCredentials(target)
    const sendable = stripMaskedSecrets(credentials)
    const testInput = () => backupDestApi.testConnection({ type: target.storage_type, credentials: sendable, remote_path: target.remote_path || target.root_path_or_id || '' })
    // EN: Secrets already saved never reach the browser, so the server tests those with its own copy.
    // JA: 保存済みの秘密情報は画面に渡らないため、サーバーが保持している情報で確認する。
    const usesSaved = !credentials.oauth_token_ref
      && (Object.values(credentials).includes(SECRET_MASK) || target.storage_type === 'local' || Object.keys(sendable).length === 0)
    if (!profileId || !usesSaved) return testInput()
    return backupDestApi.testSaved(serverId, profileId, target.id).catch((err) => {
      if (err?.response?.status !== 404) throw err
      return testInput()
    })
  }

  const test = async (target: BackupStorageTarget) => {
    setTestingId(target.id)
    try {
      const { data } = await requestTest(target)
      const message = translateI18nText(data.message, t)
      patch(target.id, {
        auth_state: data.auth_state || (data.success ? 'authenticated' : 'error'),
        last_test_status: data.success ? 'success' : 'failure',
        last_test_message: message,
        last_test_at: new Date().toISOString(),
      })
      if (data.success) toast.success(t('backup.destination.connectOk', { message }))
      else toast.error(t('backup.destination.connectFail', { message }))
    } catch (err) {
      const message = extractErrorMessage(err, t('backup.destination.testFailed'), t)
      patch(target.id, { auth_state: 'error', last_test_status: 'failure', last_test_message: message })
      toast.error(message)
    } finally {
      setTestingId(null)
    }
  }

  const uploadSample = async (target: BackupStorageTarget, file: File) => {
    if (!profileId) return
    setUploadingId(target.id)
    try {
      await backupDestApi.uploadTo(serverId, profileId, target.id, file)
      toast.success(t('backup.destination.uploadTestOk'))
    } catch (err) {
      toast.error(t('backup.destination.uploadTestFail', { message: extractErrorMessage(err, t('backup.destination.testFailed'), t) }))
    } finally {
      setUploadingId(null)
    }
  }

  return { targets, vaultClients, testingId, uploadingId, patch, add, remove, move, setPath, chooseFolder, test, uploadSample }
}

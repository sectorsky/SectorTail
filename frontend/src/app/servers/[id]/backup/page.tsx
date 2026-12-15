'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server backup administration page (/servers/[id]/backup) managing backup profiles, execution, restore, and history.
 * JA: バックアッププロファイル設定、手動実行、リストア、履歴確認を提供するサーバーバックアップ管理画面 (/servers/[id]/backup)。
 */

import { useCallback, useMemo, useState } from 'react'
import { useParams } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { Archive, CalendarRange, Play, Plus, Settings, Sparkles, Trash2, Upload } from 'lucide-react'
import toast from 'react-hot-toast'

import BackButton from '@/components/BackButton'
import ConfirmActionModal from '@/components/ConfirmActionModal'
// EN: Request immediate notification store refresh upon backup or restore trigger.
// JA: バックアップ・リストアタスク開始直後に通知ストアへ即時更新を要求。
import { refreshNotificationsNow } from '@/lib/notificationStore'
import BackupProfileModal from '@/components/backup/BackupProfileModal'
import BackupHistoryList from '@/components/backup/BackupHistoryList'
import RestoreModal from '@/components/backup/RestoreModal'
import { BackupDeleteModal, DecryptDownloadModal } from '@/components/backup/BackupActionModals'
import AppLayout from '@/components/layout/AppLayout'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import { Backup, BackupProfile } from '@/types'
import { useBackupHistory, useResolveProfileName } from '@/hooks/useBackupHistory'
// EN: Evaluate server-scoped backup permissions (create, restore, delete).
// JA: サーバー単位のバックアップ権限（作成、リストア、削除）を評価。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

const FILTER =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-surface dark:text-white sm:w-auto sm:min-w-[10.5rem]'

const normalizePreset = (preset?: string) =>
  preset === 'store' ? 'none' : (preset || 'medium')

/**
 * EN: Server backup administration page component.
 * JA: サーバーバックアップ管理ページコンポーネント。
 */
export default function BackupPage() {
  const { t } = useI18n()
  const resolveProfileName = useResolveProfileName()
  const params = useParams()
  const serverId = params.id as string
  // EN: Dynamic page title in "Server Name - Page Name" format using common.server_page_title.
  // JA: 「サーバー名 - ページ名」形式のページタイトルを生成する。
  const { title: pageTitle } = useServerPageTitle(serverId, 'backup.management_title')
  // EN: Evaluate server-scoped permissions so per-server denials take precedence over roles.
  // JA: サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const { hasServerPermission } = useAuth()
  const canBackupCreate  = hasServerPermission(PERM.BACKUP_CREATE, serverId)
  const canBackupRestore = hasServerPermission(PERM.BACKUP_RESTORE, serverId)
  const canBackupDelete  = hasServerPermission(PERM.BACKUP_DELETE, serverId)

  const { profiles, backups, loading, load, startPolling } = useBackupHistory(serverId)

  const [showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<BackupProfile | null>(null)
  const [restoreTarget, setRestoreTarget] = useState<Backup | null>(null)
  const [uploading, setUploading] = useState(false)
  const [profileFilter, setProfileFilter] = useState('all')
  const [storageFilter, setStorageFilter] = useState<string>('all')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null)
  const [downloadTarget, setDownloadTarget] = useState<Backup | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Backup | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [deleteProfileTarget, setDeleteProfileTarget] = useState<BackupProfile | null>(null)
  const [deletingProfile, setDeletingProfile] = useState(false)
  const [creatingRecommended, setCreatingRecommended] = useState(false)

  // EN: Create, edit, and safely delete backup profiles for the current server.
  // JA: サーバーのバックアッププロファイル作成・編集・確認付き削除を実行する。
  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await backupApi.updateProfile(serverId, editProfile.id, data)
      else await backupApi.createProfile(serverId, data)
      toast.success(t('common.success'))
      setShowModal(false)
      load(false)
    } catch (error: any) {
      if (isReauthCancelled(error)) return
      toast.error(extractErrorMessage(error, t('common.error'), t))
    }
  }

  const createRecommendedProfile = async () => {
    if (creatingRecommended) return
    setCreatingRecommended(true)
    try {
      // EN: Query actual existing target paths on disk so recommended profiles never store ghost entries or unexpanded globs.
      // JA: サーバー配下の実在パスを解決し、存在しないパスや未展開グロブが推奨対象へ混入するのを防ぐ。
      let recommendedTargets: string[] = []
      try {
        const targetRes = await backupApi.recommendedTargets(serverId)
        if (Array.isArray(targetRes.data?.targets)) {
          recommendedTargets = targetRes.data.targets.filter(
            (item: unknown): item is string => typeof item === 'string' && item.trim().length > 0,
          )
        }
      } catch (err) {
        logger.warn('[backup] failed to resolve recommended targets, falling back to full backup', err)
      }

      await backupApi.createProfile(serverId, {
        name: t('backup.recommended_profile_default_name'),
        target_include: JSON.stringify(recommendedTargets),
        target_exclude: JSON.stringify([]),
        max_keep_count: 7,
        max_keep_bytes: 0,
        max_keep_days: 0,
        format: 'zip',
        compression_mode: 'preset',
        compression_preset: 'medium',
        compression_level: 6,
      })
      toast.success(t('backup.recommended_profile_created'))
      load(false)
    } catch (error: any) {
      if (isReauthCancelled(error)) return
      toast.error(extractErrorMessage(error, t('common.error'), t))
    } finally {
      setCreatingRecommended(false)
    }
  }

  const confirmDeleteProfile = async () => {
    if (!deleteProfileTarget || deletingProfile) return
    setDeletingProfile(true)
    try {
      await backupApi.deleteProfile(serverId, deleteProfileTarget.id)
      toast.success(t('common.success'))
      setDeleteProfileTarget(null)
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('common.error'), t))
    } finally {
      setDeletingProfile(false)
    }
  }

  const runProfile = async (id: string) => {
    try {
      await backupApi.runProfile(serverId, id)
      window.dispatchEvent(new CustomEvent('task-started'))
      // バックアップ開始を通知ストアへ即時反映
      refreshNotificationsNow()
      startPolling()
      toast.success(t('backup.create_success'))
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.create_error'), t))
    }
  }

  // ── リストア ─────────────────────────────────────────
  const handleRestore = async (params: { path: string; options: any; source: any; profile_id?: string }) => {
    if (!restoreTarget) return
    await backupApi.restore(serverId, params.path, params.options, {
      profile_id: params.profile_id,
      source: params.source,
    })
    toast.success(t('backup.restore_success'))
    setRestoreTarget(null)
    window.dispatchEvent(new CustomEvent('task-started'))
    // EN: Dispatch task start event and trigger immediate notification refresh.
    // JA: リストア開始時にタスク開始イベントを発行し通知ストアを即時更新。
    refreshNotificationsNow()
  }

  /**
   * EN: Enrich backup existence checks before opening restore modal to determine available storage sources.
   * JA: リストアモーダル表示前に保存先の存在チェックを実行し、利用可能なストレージソースを最新化する。
   */
  const openRestoreModal = useCallback(async (backup: Backup) => {
    try {
      const res = await backupApi.list(serverId, { checkExistence: true })
      const found = (res.data?.backups || []).find((b: Backup) =>
        (backup.id && b.id === backup.id) || b.path === backup.path,
      )
      if (found) {
        setRestoreTarget(found)
        return
      }
    } catch (err) {
      logger.warn('[backup] enrich existence before restore failed', err)
    }
    setRestoreTarget(backup)
  }, [serverId])

  // ── ファイル直接アップロード ─────────────────────────
  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    setUploading(true)
    try {
      const res = await backupApi.upload(serverId, file)
      window.dispatchEvent(new CustomEvent('task-started'))
      if (res?.data?.notification_id) {
        toast.success(t('notifications.upload_success'))
      } else {
        toast.success(t('common.success'))
      }
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('notifications.upload_failed'), t))
    } finally {
      setUploading(false)
      event.target.value = ''
    }
  }

  const performDownload = async (backup: Backup, options: { decrypt?: boolean; password?: string } = {}) => {
    setDownloadingPath(backup.path)
    try {
      const res = await backupApi.downloadStream(serverId, backup.path, options)
      const blob = new Blob([res.data])
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      const fmtSuffix = backup.format ? `.${backup.format === 'tar.gz' ? 'tar.gz' : backup.format}` : ''
      const rawName = backup.name + fmtSuffix
      link.download = !options.decrypt && backup.is_encrypted && !rawName.toLowerCase().endsWith('.enc') ? `${rawName}.enc` : rawName
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)
      toast.success(t('backup.download_started'))
      setDownloadTarget(null)
    } catch (error: any) {
      let resolvedError = error
      if (error?.response?.data instanceof Blob) {
        try {
          const text = await error.response.data.text()
          const parsed = JSON.parse(text)
          resolvedError = { ...error, response: { ...error.response, data: parsed } }
        } catch {
          // EN: Ignore non-JSON error payloads returned inside blob downloads.
          // JA: Blob ダウンロード内の非 JSON エラー応答はそのまま無視する。
        }
      }
      toast.error(extractErrorMessage(resolvedError, t('backup.download_error'), t))
    } finally {
      setDownloadingPath(null)
    }
  }

  const downloadBackup = (backup: Backup) => {
    if (backup.is_encrypted) {
      setDownloadTarget(backup)
      return
    }
    void performDownload(backup)
  }

  const deleteBackup = (backup: Backup) => {
    setDeleteTarget(backup)
  }

  const confirmDeleteBackup = async (backup: Backup, deleteRemote: boolean) => {
    setDeleting(true)
    try {
      await backupApi.delete(serverId, backup.path, deleteRemote)
      toast.success(t('backup.delete_success'))
      setDeleteTarget(null)
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('common.error'), t))
    } finally {
      setDeleting(false)
    }
  }

  // EN: Filter backup history by profile, storage type, and date range. / JA: プロファイル・保存先・日付範囲によるバックアップ履歴絞り込み。
  const filteredBackups = useMemo(() => backups.filter((backup) => {
    if (profileFilter !== 'all' && backup.profile_id !== profileFilter) return false
    if (storageFilter !== 'all') {
      const types = backup.storage_types || []
      if (!types.includes(storageFilter)) return false
    }
    const stamp = new Date(backup.created_at)
    if (dateFrom && stamp < new Date(`${dateFrom}T00:00:00`)) return false
    if (dateTo && stamp > new Date(`${dateTo}T23:59:59`)) return false
    return true
  }), [backups, dateFrom, dateTo, profileFilter, storageFilter])

  const availableStorageTypes = useMemo(() => {
    const set = new Set<string>()
    backups.forEach((b) => (b.storage_types || []).forEach((t) => set.add(t)))
    return Array.from(set).sort()
  }, [backups])

  const storageLabelKey = (st: string) => `backup.source_label_${st}`

  return (
    <AppLayout requiredPermission="server.backup.read" title={pageTitle} maxWidth="standard">
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Archive size={20} className="text-purple-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('backup.profiles')}</h2>
          </div>
          {/* EN: Create profile button shown when user has backup create permission. / JA: バックアップ作成権限保持時のみプロファイル作成ボタンを表示。 */}
          {canBackupCreate && (
            <motion.button whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.96 }} onClick={() => { setEditProfile(null); setShowModal(true) }} className="btn-puffy px-5 py-3 text-sm font-black text-gray-700">
              <Plus size={14} className="mr-2 inline" />
              {t('backup.create_profile')}
            </motion.button>
          )}
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {profiles.map((profile) => (
            <div key={profile.id} className="card-puffy flex flex-col p-5">
              <div className="mb-3 flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-black text-gray-800 dark:text-white">{resolveProfileName(profile.name)}</h3>
                  <p className="mt-1 text-xs text-gray-400">{t('backup.format_label')}: {profile.format} · {t(`backup.compression_preset_${normalizePreset(profile.compression_preset)}`)}</p>
                </div>
                <div className="flex gap-2">
                  {/* EN: Profile edit and delete buttons shown when user has corresponding permissions. / JA: 対応権限保持時のみプロファイル編集・削除ボタンを表示。 */}
                  {canBackupCreate && (
                    <button onClick={() => { setEditProfile(profile); setShowModal(true) }} aria-label={t('common.edit')} className="min-h-10 min-w-10 rounded-2xl p-2.5 text-gray-500 transition hover:bg-pastel-blue/20 lg:min-h-9 lg:min-w-9 lg:p-2 dark:hover:bg-dream-bg"><Settings size={18} /></button>
                  )}
                  {canBackupDelete && (
                    <button onClick={() => setDeleteProfileTarget(profile)} aria-label={t('common.delete')} className="min-h-10 min-w-10 rounded-2xl p-2.5 text-red-400 transition hover:bg-red-50 lg:min-h-9 lg:min-w-9 lg:p-2 dark:hover:bg-red-500/10"><Trash2 size={18} /></button>
                  )}
                </div>
              </div>
              <div className="mb-4 flex-1 space-y-1 text-xs text-gray-500 dark:text-gray-300">
                <p>{t('backup.keep_label')}: {profile.max_keep_count || '∞'} / {profile.max_keep_days || '∞'} / {Math.floor(profile.max_keep_bytes / (1024 ** 3)) || '∞'} GB</p>
                <p>{t('backup.local_storage_path')}: {profile.storage_path || t('backup.default_destination')}</p>
              </div>
              {/* EN: Backup execution button shown when user has backup create permission. / JA: バックアップ作成権限保持時のみ即時実行ボタンを表示。 */}
              {canBackupCreate && (
                <motion.button whileHover={{ scale: 1.03, y: -1 }} whileTap={{ scale: 0.97 }} onClick={() => runProfile(profile.id)} className="btn-puffy w-full py-3 text-sm font-black text-gray-700">
                  <Play size={14} className="mr-2 inline" />
                  {t('backup.run_now')}
                </motion.button>
              )}
            </div>
          ))}
          {profiles.length === 0 && !loading && (
            <div className="col-span-full card-puffy p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-2 border-dashed border-pastel-pink/40 dark:border-dream-border">
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-base font-black text-gray-800 dark:text-white">
                  <Sparkles size={18} className="text-pastel-pink dark:text-dream-neon-pink" />
                  <span>{t('backup.recommended_quick_title')}</span>
                </div>
                <p className="text-xs text-gray-500 dark:text-gray-300 leading-relaxed">
                  {t('backup.recommended_quick_desc')}
                </p>
              </div>
              {canBackupCreate && (
                <button
                  type="button"
                  disabled={creatingRecommended}
                  onClick={() => void createRecommendedProfile()}
                  className="btn-puffy px-5 py-3 text-sm font-black text-gray-700 shrink-0 disabled:opacity-50"
                >
                  <Sparkles size={14} className="mr-1.5 inline" />
                  {creatingRecommended ? t('common.loading') : t('backup.recommended_quick_btn')}
                </button>
              )}
            </div>
          )}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-black text-gray-800 dark:text-white">{t('backup.history')}</h2>
          <div className="flex w-full flex-wrap items-stretch gap-2 xl:w-auto xl:justify-end">
            <select value={profileFilter} onChange={(event) => setProfileFilter(event.target.value)} className={FILTER}>
              <option value="all">{t('backup.filter_all_profiles')}</option>
              {profiles.map((profile) => <option key={profile.id} value={profile.id}>{resolveProfileName(profile.name)}</option>)}
            </select>
            <select value={storageFilter} onChange={(event) => setStorageFilter(event.target.value)} className={FILTER}>
              <option value="all">{t('backup.source_filter_all')}</option>
              {availableStorageTypes.map((st) => (
                <option key={st} value={st}>{t(storageLabelKey(st)) || st}</option>
              ))}
            </select>
            <div className="flex w-full flex-col gap-2 rounded-[24px] border border-pastel-blue/30 bg-white/70 px-3 py-2 sm:flex-row sm:items-center dark:border-dream-border dark:bg-dream-surface/80 xl:w-auto">
              <div className="flex items-center gap-2 px-1 text-xs font-black text-gray-500">
                <CalendarRange size={16} className="text-pink-400" />
                <span>{t('backup.date_range')}</span>
              </div>
              <div className="flex flex-1 flex-wrap items-center gap-2">
                <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className={`${FILTER} flex-1 basis-[11rem] sm:min-w-[9rem]`} />
                <span className="px-1 text-center text-xs font-black text-gray-400">→</span>
                <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className={`${FILTER} flex-1 basis-[11rem] sm:min-w-[9rem]`} />
              </div>
            </div>
            {/* EN: Backup archive upload control shown when user has backup create permission. / JA: バックアップ作成権限保持時のみアーカイブアップロード欄を表示。 */}
            {canBackupCreate && (
              <label className="btn-puffy flex cursor-pointer items-center justify-center px-4 py-3 text-sm font-black text-gray-700 xl:self-center">
                <Upload size={14} className="mr-2 inline" />
                {uploading ? t('common.loading') : t('common.add')}
                <input type="file" accept=".zip,.tar.gz,.tgz,.7z,.enc" className="hidden" onChange={handleUpload} disabled={uploading} />
              </label>
            )}
          </div>
        </div>
        <div className="card-puffy p-4">
          <BackupHistoryList
            canRestore={canBackupRestore}
            canDelete={canBackupDelete}
            loading={loading}
            backups={filteredBackups}
            resolveProfileName={resolveProfileName}
            onDownload={downloadBackup}
            onRestore={openRestoreModal}
            onDelete={deleteBackup}
            downloadingPath={downloadingPath}
          />
        </div>
      </div>
      <AnimatePresence>
        {showModal && <BackupProfileModal serverId={serverId} profile={editProfile} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
        {restoreTarget && <RestoreModal serverId={serverId} backup={restoreTarget} onRestore={handleRestore} onClose={() => setRestoreTarget(null)} />}
        {downloadTarget && (
          <DecryptDownloadModal
            backup={downloadTarget}
            downloading={downloadingPath === downloadTarget.path}
            onDownload={performDownload}
            onClose={() => setDownloadTarget(null)}
          />
        )}
        {deleteTarget && (
          <BackupDeleteModal
            backup={deleteTarget}
            deleting={deleting}
            onConfirm={confirmDeleteBackup}
            onClose={() => setDeleteTarget(null)}
          />
        )}
      </AnimatePresence>
      <ConfirmActionModal
        open={Boolean(deleteProfileTarget)}
        tone="danger"
        loading={deletingProfile}
        title={t('common.delete')}
        description={deleteProfileTarget ? `${t('common.confirm')} (${resolveProfileName(deleteProfileTarget.name)})` : ''}
        confirmLabel={t('common.delete')}
        onCancel={() => setDeleteProfileTarget(null)}
        onConfirm={confirmDeleteProfile}
      />
    </AppLayout>
  )
}

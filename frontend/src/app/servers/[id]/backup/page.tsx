'use client'
/**
 * バックアップ管理ページ。
 *
 * ──────────────────────────────────────────────────────────────────
 * 今回 (バックアップ履歴の上書き・重複表示問題) の修正点
 * ──────────────────────────────────────────────────────────────────
 *
 *   * バックエンド側 (``services/backup_history.py``) で
 *     「1 ``Backup`` row = 1 履歴カード」 (集約しない) に変更されたため、
 *     このページ側では:
 *       - React の key を ``backup.id`` を最優先で用いる安定キーに統一
 *         (旧: ``backup.id || backup.path || `${profile_id}:${name}``)
 *       - load / polling / トースト抑制等のロジックは
 *         ``useBackupHistory`` フックに切り出して page.tsx を薄くする
 *       - 履歴カードのプレゼンテーションは ``BackupHistoryList`` に分離
 *
 *     これにより、 「1 件・2 件・3 件以降カードがある状態で
 *     再度バックアップを実行 → 既存カードが上書きされる」 経路が
 *     存在しなくなる (= 既存カードと新規カードは ``backup.id`` が
 *     必ず違うので、 React の差分計算で別カード扱いになる)。
 *
 *   * リストア候補表示も同フック経由のデータをそのまま渡すだけで、
 *     「3 つ目と 4 つ目の実体が両方候補として並ぶ」 不具合は解消される
 *     (= バックエンドが集約しなくなったため、 ``backup.sources`` には
 *      その row 1 件分のローカル + 同プロファイルの外部保存先のみが入る)。
 *
 *   * 過去の修正 (リアルタイム反映 / トースト抑制 / リストア前の
 *     ``check_existence`` 詰め直し) はそのまま維持している。
 */
import { useCallback, useMemo, useState } from 'react'
import { useParams } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { Archive, CalendarRange, Play, Plus, Settings, Trash2, Upload } from 'lucide-react'
import toast from 'react-hot-toast'

import BackButton from '@/components/BackButton'
// [TSK-04] バックアップ / リストア開始直後に通知ストアへ即時リフレッシュを要求
import { refreshNotificationsNow } from '@/lib/notificationStore'
import BackupProfileModal from '@/components/backup/BackupProfileModal'
import BackupHistoryList from '@/components/backup/BackupHistoryList'
import RestoreModal from '@/components/backup/RestoreModal'
import AppLayout from '@/components/layout/AppLayout'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { backupApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import { Backup, BackupProfile } from '@/types'
import { useBackupHistory, useResolveProfileName } from '@/hooks/useBackupHistory'
// [今回追加] バックアップ機能単位権限 (create / restore / delete) による UI 表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

const FILTER =
  'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-surface dark:text-white sm:min-w-[10.5rem]'

const normalizePreset = (preset?: string) =>
  preset === 'store' ? 'none' : (preset || 'medium')

export default function BackupPage() {
  const { t } = useI18n()
  const resolveProfileName = useResolveProfileName()
  const params = useParams()
  const serverId = params.id as string
  // [改修①] ページタイトルを「サーバー名 - ページ名」形式で表示する
  // (i18n キー common.server_page_title を使用)。
  const { title: pageTitle } = useServerPageTitle(serverId, 'backup.management_title')
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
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

  // ── プロファイル CRUD ────────────────────────────────
  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await backupApi.updateProfile(serverId, editProfile.id, data)
      else await backupApi.createProfile(serverId, data)
      toast.success(t('common.success'))
      setShowModal(false)
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('common.error')))
    }
  }

  const handleDeleteProfile = async (id: string) => {
    if (!confirm(t('common.confirm'))) return
    try {
      await backupApi.deleteProfile(serverId, id)
      toast.success(t('common.success'))
      load(false)
    } catch {
      toast.error(t('common.error'))
    }
  }

  const runProfile = async (id: string) => {
    try {
      await backupApi.runProfile(serverId, id)
      window.dispatchEvent(new CustomEvent('task-started'))
      // [TSK-04] バックアップ開始を通知ストアへ即時反映
      refreshNotificationsNow()
      startPolling()
      toast.success(t('backup.create_success'))
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.create_error')))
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
    // [TSK-04] リストア開始を通知ストアへ即時反映
    refreshNotificationsNow()
  }

  /**
   * リストアボタン押下時に ``check_existence=true`` で履歴を詳細取得し、
   * 各 source の available / unavailable_reason を最新化してからモーダルを開く。
   * 失敗してもモーダルは開ける (RestoreModal 側でも個別チェックする)。
   *
   * 不具合修正: 「1 row = 1 カード」 になったので、 ``b.id === backup.id``
   * の照合が常に意図通り動く (= 旧仕様では複数 row が同じカードに集約され、
   * id 突き合わせの結果に他バックアップ実体まで混ざっていた)。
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
      // eslint-disable-next-line no-console
      console.warn('[backup] enrich existence before restore failed', err)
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
      toast.error(extractErrorMessage(error, t('notifications.upload_failed')))
    } finally {
      setUploading(false)
      event.target.value = ''
    }
  }

  const downloadBackup = async (backup: Backup) => {
    setDownloadingPath(backup.path)
    try {
      const res = await backupApi.downloadStream(serverId, backup.path)
      const blob = new Blob([res.data])
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = backup.name + (backup.format ? `.${backup.format === 'tar.gz' ? 'tar.gz' : backup.format}` : '')
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)
      toast.success(t('backup.download_started'))
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.download_error')))
    } finally {
      setDownloadingPath(null)
    }
  }

  const deleteBackup = async (path: string) => {
    if (!confirm(t('backup.delete_confirm'))) return
    await backupApi.delete(serverId, path)
    toast.success(t('backup.delete_success'))
    load(false)
  }

  // ── 履歴フィルタ ─────────────────────────────────────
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
    <AppLayout requiredPermission="server.backup.read" title={pageTitle}>
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Archive size={20} className="text-purple-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('backup.profiles')}</h2>
          </div>
          {/* [今回追加] プロファイル作成は server.backup.create 権限保持時のみ表示 */}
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
                  {/* [今回追加] プロファイル編集は server.backup.create、削除は server.backup.delete 権限保持時のみ表示 */}
                  {canBackupCreate && (
                    <button onClick={() => { setEditProfile(profile); setShowModal(true) }} className="min-h-12 min-w-12 rounded-2xl p-3 text-gray-500 transition hover:bg-pastel-blue/20 dark:hover:bg-dream-bg"><Settings size={20} /></button>
                  )}
                  {canBackupDelete && (
                    <button onClick={() => handleDeleteProfile(profile.id)} className="min-h-12 min-w-12 rounded-2xl p-3 text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10"><Trash2 size={20} /></button>
                  )}
                </div>
              </div>
              <div className="mb-4 flex-1 space-y-1 text-xs text-gray-500 dark:text-gray-300">
                <p>{t('backup.keep_label')}: {profile.max_keep_count || '∞'} / {profile.max_keep_days || '∞'} / {Math.floor(profile.max_keep_bytes / (1024 ** 3)) || '∞'} GB</p>
                <p>{t('backup.local_storage_path')}: {profile.storage_path || t('backup.default_destination')}</p>
              </div>
              {/* [今回追加] バックアップ実行は server.backup.create 権限保持時のみ表示 */}
              {canBackupCreate && (
                <motion.button whileHover={{ scale: 1.03, y: -1 }} whileTap={{ scale: 0.97 }} onClick={() => runProfile(profile.id)} className="btn-puffy w-full py-3 text-sm font-black text-gray-700">
                  <Play size={14} className="mr-2 inline" />
                  {t('backup.run_now')}
                </motion.button>
              )}
            </div>
          ))}
          {profiles.length === 0 && !loading && <div className="col-span-full rounded-[32px] border-2 border-dashed border-pastel-blue/30 py-12 text-center text-gray-400 dark:border-dream-border">{t('backup.no_profiles')}</div>}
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
            {/* [今回追加] アーカイブのアップロードは server.backup.create 権限保持時のみ表示 */}
            {canBackupCreate && (
              <label className="btn-puffy flex cursor-pointer items-center justify-center px-4 py-3 text-sm font-black text-gray-700 xl:self-center">
                <Upload size={14} className="mr-2 inline" />
                {uploading ? t('common.loading') : t('common.add')}
                <input type="file" accept=".zip,.tar.gz,.tgz,.7z" className="hidden" onChange={handleUpload} disabled={uploading} />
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
      </AnimatePresence>
    </AppLayout>
  )
}

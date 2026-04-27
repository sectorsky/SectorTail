'use client'
/**
 * バックアップ管理ページ。
 *
 * 修正 (今回):
 *  1. 「今すぐ実行」ボタンを `btn-puffy` 共通スタイルに揃える (見た目が他と違っていた問題)。
 *  2. バックアップ履歴の各行に「ダウンロード」ボタンを追加。
 *     `backupApi.downloadStream` で署名付きストリームを取得して Blob 経由でダウンロード。
 *  3. 「ローカルから追加」アップロードを通知センター対象に統合 (バックエンド側で Notification を発行)。
 *     アップロード成功ポップアップは API レスポンス受信 **後** にのみ表示する。
 *  4. 履歴の表示日時を `useAppSettings().formatDateTZ` に変更し、全体設定タイムゾーンを反映する。
 *  5. 文言はすべて i18n キー (`t(...)`) 経由。
 */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { useParams } from 'next/navigation'
import { AnimatePresence, motion } from 'framer-motion'
import { Archive, CalendarRange, Download, Play, Plus, Settings, Trash2, Upload } from 'lucide-react'
import toast from 'react-hot-toast'

import BackButton from '@/components/BackButton'
import BackupProfileModal from '@/components/backup/BackupProfileModal'
import RestoreModal from '@/components/backup/RestoreModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { backupApi } from '@/lib/api'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import { Backup, BackupProfile } from '@/types'

const FILTER = 'w-full min-w-0 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-surface dark:text-white sm:min-w-[10.5rem]'
const normalizePreset = (preset?: string) => preset === 'store' ? 'none' : (preset || 'medium')

export default function BackupPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const params = useParams()
  const serverId = params.id as string
  const [profiles, setProfiles] = useState<BackupProfile[]>([])
  const [backups, setBackups] = useState<Backup[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [editProfile, setEditProfile] = useState<BackupProfile | null>(null)
  const [restoreTarget, setRestoreTarget] = useState<Backup | null>(null)
  const [uploading, setUploading] = useState(false)
  const [profileFilter, setProfileFilter] = useState('all')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  // 修正: ダウンロード処理中の uid セット (二重押下抑止)
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const [profileRes, backupRes] = await Promise.all([backupApi.listProfiles(serverId), backupApi.list(serverId)])
      setProfiles(profileRes.data)
      setBackups(backupRes.data.backups)
    } catch {
      toast.error(t('backup.load_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { load() }, [load])

  const handleSaveProfile = async (data: any) => {
    try {
      if (editProfile) await backupApi.updateProfile(serverId, editProfile.id, data)
      else await backupApi.createProfile(serverId, data)
      toast.success(t('common.success'))
      setShowModal(false)
      load()
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('common.error')))
    }
  }

  const handleDeleteProfile = async (id: string) => {
    if (!confirm(t('common.confirm'))) return
    try {
      await backupApi.deleteProfile(serverId, id)
      toast.success(t('common.success'))
      load()
    } catch {
      toast.error(t('common.error'))
    }
  }

  const runProfile = async (id: string) => {
    try {
      await backupApi.runProfile(serverId, id)
      // 通知センター更新トリガ
      window.dispatchEvent(new CustomEvent('task-started'))
      toast.success(t('backup.create_success'))
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.create_error')))
    }
  }

  const handleRestore = async (options: any) => {
    if (!restoreTarget) return
    try {
      await backupApi.restore(serverId, restoreTarget.path, options)
      toast.success(t('backup.restore_success'))
      setRestoreTarget(null)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.restore_error')))
    }
  }

  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    setUploading(true)
    try {
      // 修正: バックエンドが notification を発行するため、UI 側はレスポンス受信後に成功 toast を出す。
      const res = await backupApi.upload(serverId, file)
      // 通知センターの即時更新トリガ
      window.dispatchEvent(new CustomEvent('task-started'))
      if (res?.data?.notification_id) {
        toast.success(t('notifications.upload_success'))
      } else {
        toast.success(t('common.success'))
      }
      load()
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
    load()
  }

  const filteredBackups = useMemo(() => backups.filter((backup) => {
    if (profileFilter !== 'all' && backup.profile_id !== profileFilter) return false
    const stamp = new Date(backup.created_at)
    if (dateFrom && stamp < new Date(`${dateFrom}T00:00:00`)) return false
    if (dateTo && stamp > new Date(`${dateTo}T23:59:59`)) return false
    return true
  }), [backups, dateFrom, dateTo, profileFilter])

  return (
    <AppLayout title={t('backup.management_title')}>
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Archive size={20} className="text-purple-400" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('backup.profiles')}</h2>
          </div>
          <motion.button whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.96 }} onClick={() => { setEditProfile(null); setShowModal(true) }} className="btn-puffy px-5 py-3 text-sm font-black text-gray-700">
            <Plus size={14} className="mr-2 inline" />
            {t('backup.create_profile')}
          </motion.button>
        </div>
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {profiles.map((profile) => (
            <div key={profile.id} className="card-puffy flex flex-col p-5">
              <div className="mb-3 flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-black text-gray-800 dark:text-white">{profile.name}</h3>
                  <p className="mt-1 text-xs text-gray-400">{t('backup.format_label')}: {profile.format} · {t(`backup.compression_preset_${normalizePreset(profile.compression_preset)}`)}</p>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => { setEditProfile(profile); setShowModal(true) }} className="min-h-12 min-w-12 rounded-2xl p-3 text-gray-500 transition hover:bg-pastel-blue/20 dark:hover:bg-dream-bg"><Settings size={20} /></button>
                  <button onClick={() => handleDeleteProfile(profile.id)} className="min-h-12 min-w-12 rounded-2xl p-3 text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10"><Trash2 size={20} /></button>
                </div>
              </div>
              <div className="mb-4 flex-1 space-y-1 text-xs text-gray-500 dark:text-gray-300">
                <p>{t('backup.keep_label')}: {profile.max_keep_count || '∞'} / {profile.max_keep_days || '∞'} / {Math.floor(profile.max_keep_bytes / (1024 ** 3)) || '∞'} GB</p>
                <p>{t('backup.local_storage_path')}: {profile.storage_path || t('backup.default_destination')}</p>
              </div>
              {/* 修正: 共通 btn-puffy スタイルに揃える */}
              <motion.button
                whileHover={{ scale: 1.03, y: -1 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => runProfile(profile.id)}
                className="btn-puffy w-full py-3 text-sm font-black text-gray-700"
              >
                <Play size={14} className="mr-2 inline" />
                {t('backup.run_now')}
              </motion.button>
            </div>
          ))}
          {profiles.length === 0 && !loading && <div className="col-span-full rounded-[32px] border-2 border-dashed border-pastel-blue/30 py-12 text-center text-gray-400 dark:border-dream-border">{t('backup.no_profiles')}</div>}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-black text-gray-800 dark:text-white">{t('backup.history')}</h2>
          <div className="flex w-full flex-wrap items-stretch gap-2 xl:w-auto xl:justify-end">
            <select value={profileFilter} onChange={(event) => setProfileFilter(event.target.value)} className={FILTER}>
              <option value="all">{t('backup.filter_all_profiles')}</option>
              {profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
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
            <label className="btn-puffy flex cursor-pointer items-center justify-center px-4 py-3 text-sm font-black text-gray-700 xl:self-center">
              <Upload size={14} className="mr-2 inline" />
              {uploading ? t('common.loading') : t('common.add')}
              <input type="file" accept=".zip,.tar.gz,.tgz,.7z" className="hidden" onChange={handleUpload} disabled={uploading} />
            </label>
          </div>
        </div>
        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : filteredBackups.length === 0 ? (
            <div className="py-16 text-center text-gray-400">
              <Archive size={48} className="mx-auto mb-3 opacity-30" />
              {t('backup.no_backups')}
            </div>
          ) : (
            <div className="space-y-3">
              {/* 修正 (不具合 ⑥):
                  モバイルでは「flex-wrap + flex-1」と「break-all」の組み合わせで
                  md5/sha-256 が 1 文字ずつ改行されていた。
                  今回は flex-col / sm:flex-row レイアウトに切り替え、
                  モバイルではボタン群を下段にスタックさせる。
                  ハッシュ表示は狭い領域でも読めるよう、monospace + break-all + min-w-0
                  の組み合わせで 1 行 1 要素とし、ボタンとの庅を取り合いさせない。 */}
              {filteredBackups.map((backup) => (
                <div
                  key={backup.path}
                  className="flex flex-col gap-3 rounded-[28px] bg-pastel-blue/10 p-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-4 dark:bg-dream-surface"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-black text-gray-700 dark:text-white">{backup.name}</p>
                    {/* 修正: 全体設定の TZ を反映 */}
                    <p className="truncate text-xs text-gray-400">{backup.profile_name || t('backup.no_profile')} · {formatDateTZ(backup.created_at)} · {formatBytes(backup.size_bytes)}</p>
                    <div className="mt-2 space-y-1 text-[11px] text-gray-400">
                      {/* 修正 (⑥): 狭い画面でもハッシュが 1 文字ずつ折り返さないように、
                          親を min-w-0 で狭わし、子要素を monospace + break-all で表示し、
                          不足分は改行させる (文字間にスペースもそうだが、ハッシュには
                          スペースがないため break-all を使う)。
                          ボタン群は下段に退避させたため、この領域は画面幅より狭くならない。 */}
                      <p className="flex flex-col sm:flex-row sm:items-baseline sm:gap-2">
                        <span className="font-black shrink-0">{t('backup.checksum_md5')}:</span>
                        <span className="font-mono break-all">{backup.checksum_md5 || '-'}</span>
                      </p>
                      <p className="flex flex-col sm:flex-row sm:items-baseline sm:gap-2">
                        <span className="font-black shrink-0">{t('backup.checksum_sha256')}:</span>
                        <span className="font-mono break-all">{backup.checksum_sha256 || '-'}</span>
                      </p>
                    </div>
                  </div>
                  {/* 修正 (⑥): モバイルではボタン群が下段、デスクトップでは右側。
                       さらにタップしやすさのため、モバイルではボタンを grid-cols-3 で主要アクションを横並びにし、
                       デスクトップでは flex 並びとして表示させる。 */}
                  <div className="grid grid-cols-3 gap-2 sm:flex sm:flex-wrap sm:items-center sm:gap-2">
                    <button
                      onClick={() => downloadBackup(backup)}
                      disabled={downloadingPath === backup.path}
                      className="rounded-2xl bg-emerald-50 px-3 py-3 text-xs font-black text-emerald-600 transition hover:bg-emerald-100 disabled:opacity-50 sm:px-4 sm:text-sm dark:bg-emerald-500/10 dark:text-emerald-300"
                    >
                      <Download size={14} className="mr-1 inline" />
                      {downloadingPath === backup.path ? t('common.loading') : t('backup.download')}
                    </button>
                    <button
                      onClick={() => setRestoreTarget(backup)}
                      className="rounded-2xl bg-blue-50 px-3 py-3 text-xs font-black text-blue-600 transition hover:bg-blue-100 sm:px-4 sm:text-sm dark:bg-blue-500/10 dark:text-blue-300"
                    >
                      {t('backup.restore')}
                    </button>
                    <button
                      onClick={() => deleteBackup(backup.path)}
                      className="rounded-2xl bg-red-50 px-3 py-3 text-xs font-black text-red-500 transition hover:bg-red-100 sm:px-4 sm:text-sm dark:bg-red-500/10 dark:text-red-300"
                    >
                      {t('backup.delete')}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
      <AnimatePresence>
        {showModal && <BackupProfileModal serverId={serverId} profile={editProfile} onSave={handleSaveProfile} onClose={() => setShowModal(false)} />}
        {restoreTarget && <RestoreModal serverId={serverId} backupPath={restoreTarget.path} backupName={restoreTarget.name} onRestore={handleRestore} onClose={() => setRestoreTarget(null)} />}
      </AnimatePresence>
    </AppLayout>
  )
}

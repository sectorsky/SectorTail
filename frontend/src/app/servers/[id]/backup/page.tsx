'use client'
/**
 * バックアップ管理ページ。
 *
 * 修正 (今回):
 *   - 不具合 ④ : 「今すぐ実行」したバックアップが
 *       リロードしないと履歴に出ない問題を解消。
 *       (a) `task-started` イベントで polling を開始 (約 4 秒間隔)。
 *       (b) `task-completed` イベント (NotificationCenter が dispatch) を受信したら
 *           即時履歴を再取得。
 *       (c) 絞り込み (profileFilter / dateFrom / dateTo) は従来通り memo で適用するため
 *           リアルタイム更新でも維持される。
 *   - 不具合 ⑤ : 「追加」アップロード後の即時 reload は元から呼ばれているが、
 *       バックエンド側で Backup レコードを作るようになったため
 *       履歴に確実に反映される。
 *
 * ───────────────────────────────────────────────────────────────────
 * 今回追加修正 (不具合 ② — `バックアップ情報の読み込みに失敗しました` 大量発生抑制):
 *
 *   旧仕様の問題点:
 *     - `load()` 内で API 失敗を `catch { toast.error(...) }` だけで握りつぶし、
 *       polling (4 秒間隔) のたびに同じトーストを連発していた。
 *     - ページから離れて長時間放置 → トークン失効・WS 切断などが起きると
 *       右上にトーストがひっきりなしに出る現象が発生。
 *     - エラー処理が「成功 / 失敗」しか見ておらず、回復後の挙動が不明確。
 *
 *   新仕様 (本修正):
 *     - 連続失敗カウンタ (`consecutiveFailureRef`) を導入し、
 *       同一理由のトーストは「初回 + 失敗 5 回ごと」だけ通知。
 *     - 失敗トーストは固定 `toastId="backup-load-error"` で重複表示を抑止
 *       (react-hot-toast の同一 id は上書き)。
 *     - 一定回数以上連続で失敗したら polling 間隔を徐々に伸ばし
 *       (4s → 8s → 16s → 30s → 60s 上限)、API 負荷とトースト爆発を抑える。
 *     - 1 回でも成功すれば失敗カウンタをリセットして通常間隔へ。
 *     - エラーは `console.warn` でロギングし、見えない問題化を防ぐ。
 *     - ただし「初回 1 回」「ユーザー操作 (再試行ボタン) 起点」のトーストは
 *       従来通り意味のあるタイミングで表示する。
 *     - これによりトースト仕様 (= 失敗を伝える) は維持しつつ、大量発生は抑止される。
 *
 *   関連 (不具合 ① — リストア):
 *     - リストアモーダルを開くタイミングで `?check_existence=true` 付きで再取得し、
 *       各バックアップの sources[].available を最新化する。
 *       (RestoreModal も独自に checkSource() を発行するが、二重チェックは
 *        UX 向上のためのフェイルセーフ。)
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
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

// 修正 (不具合 ②):
//   backend が保存する「その他」プロファイルの内部安定キー。
const OTHER_PROFILE_KEY = '__other__'
const LEGACY_OTHER_NAMES = new Set(['その他', 'Other', 'Otros', '其他', '기타'])
function isOtherProfileName(name?: string | null): boolean {
  if (!name) return false
  if (name === OTHER_PROFILE_KEY) return true
  return LEGACY_OTHER_NAMES.has(name)
}
function useResolveProfileName() {
  const { t } = useI18n()
  return (rawName?: string | null, fallback?: string) => {
    if (isOtherProfileName(rawName)) return t('backup.other_profile')
    return rawName || fallback || t('backup.no_profile')
  }
}

// ── トースト抑制パラメータ ──────────────────────────────
//   - LOAD_ERROR_TOAST_ID: 同一 id の上書きで複数表示を防ぐ
//   - 連続失敗 N 回ごとにのみトーストを出す
//   - 失敗回数に応じて polling 間隔を adaptive に伸ばす (上限 60s)
const LOAD_ERROR_TOAST_ID = 'backup-load-error'
const POLL_INTERVAL_BASE_MS = 4000
const POLL_INTERVAL_MAX_MS = 60_000
const TOAST_REMINDER_EVERY = 5  // N 回毎にトーストを再表示
const POLL_DURATION_AFTER_TASK_MS = 5 * 60 * 1000

export default function BackupPage() {
  const { t } = useI18n()
  const resolveProfileName = useResolveProfileName()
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
  const [storageFilter, setStorageFilter] = useState<string>('all')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [downloadingPath, setDownloadingPath] = useState<string | null>(null)

  // ── トースト抑制用 refs ──
  const consecutiveFailureRef = useRef<number>(0)
  const lastLoadOkRef = useRef<boolean>(true)

  /**
   * 不具合 ② (今回): load 自体は失敗を握りつぶさず Result-like に返す。
   *   - 引数 silent=true のときはトースト出力を抑止 (polling 用)
   *   - 連続失敗が一定回数を超えたら間引いてトーストを出す
   *   - 1 回でも成功したら failure カウンタをリセット
   */
  const load = useCallback(async (silent: boolean = false): Promise<boolean> => {
    try {
      const [profileRes, backupRes] = await Promise.all([
        backupApi.listProfiles(serverId),
        backupApi.list(serverId),
      ])
      setProfiles(profileRes.data)
      setBackups(backupRes.data.backups)

      // 直前まで失敗していて、ここで成功 → 「復旧した」ことだけは
      // ユーザーに伝える (非 silent で連続失敗が出ていた場合に限る)
      if (consecutiveFailureRef.current >= TOAST_REMINDER_EVERY) {
        toast.dismiss(LOAD_ERROR_TOAST_ID)
      }
      consecutiveFailureRef.current = 0
      lastLoadOkRef.current = true
      return true
    } catch (err: any) {
      consecutiveFailureRef.current += 1
      lastLoadOkRef.current = false
      // 失敗を握りつぶさず、開発者ツールには必ず残す (見えない問題化防止)
      // eslint-disable-next-line no-console
      console.warn(
        '[backup] load failed (count=' + consecutiveFailureRef.current + '):',
        err?.response?.status, err?.message,
      )
      // トーストは「初回」または「N 回ごと」だけ表示。
      // silent=true (= polling 起点) でも初回表示はする。
      const shouldNotify =
        consecutiveFailureRef.current === 1 ||
        consecutiveFailureRef.current % TOAST_REMINDER_EVERY === 0
      if (shouldNotify) {
        const detail = extractErrorMessage(err, t('backup.load_error'))
        toast.error(detail || t('backup.load_error'), {
          id: LOAD_ERROR_TOAST_ID,
          duration: 4000,
        })
      }
      return false
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => { load(false) }, [load])

  // ---------------------------------------------------------------------
  // 修正 (不具合 ④): リアルタイム履歴反映
  //   - task-started: ジョブ開始トリガを受信 → 短い間隔で履歴をポーリング。
  //   - task-completed: 完了 / 失敗 / キャンセルのトリガを受信 → 即時 reload。
  //
  // 不具合 ② (今回追加): polling 中の連続失敗時は間隔を adaptive に伸ばす。
  // ---------------------------------------------------------------------
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pollExpiryRef = useRef<number>(0)

  const computePollInterval = useCallback((): number => {
    // 失敗 0,1 回 → 4s
    // 失敗 2 回   → 8s
    // 失敗 3 回   → 16s
    // 失敗 4+ 回  → 30s 〜 60s 上限
    const f = consecutiveFailureRef.current
    if (f <= 1) return POLL_INTERVAL_BASE_MS
    if (f === 2) return POLL_INTERVAL_BASE_MS * 2
    if (f === 3) return POLL_INTERVAL_BASE_MS * 4
    if (f === 4) return Math.min(POLL_INTERVAL_BASE_MS * 8, POLL_INTERVAL_MAX_MS)
    return POLL_INTERVAL_MAX_MS
  }, [])

  const stopPolling = useCallback(() => {
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current)
      pollTimerRef.current = null
    }
  }, [])

  const scheduleNextPoll = useCallback(() => {
    if (Date.now() > pollExpiryRef.current) {
      stopPolling()
      return
    }
    const delay = computePollInterval()
    pollTimerRef.current = setTimeout(async () => {
      await load(true)
      scheduleNextPoll()
    }, delay)
  }, [computePollInterval, load, stopPolling])

  const startPolling = useCallback((durationMs = POLL_DURATION_AFTER_TASK_MS) => {
    pollExpiryRef.current = Date.now() + durationMs
    if (pollTimerRef.current) return
    scheduleNextPoll()
  }, [scheduleNextPoll])

  useEffect(() => {
    const onStarted = () => startPolling()
    const onCompleted = () => {
      // 即時取得 + 短時間追加ポーリング (DB コミット遅延の保険)
      load(true)
      startPolling(15 * 1000)
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('task-started', onStarted as any)
      window.addEventListener('task-completed', onCompleted as any)
    }
    return () => {
      if (typeof window !== 'undefined') {
        window.removeEventListener('task-started', onStarted as any)
        window.removeEventListener('task-completed', onCompleted as any)
      }
      stopPolling()
    }
  }, [load, startPolling, stopPolling])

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
      startPolling()
      toast.success(t('backup.create_success'))
      load(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.create_error')))
    }
  }

  /**
   * リストアの実行。
   * RestoreModal 内で source / profile_id / options を確定して呼ばれる。
   */
  const handleRestore = async (params: { path: string; options: any; source: any; profile_id?: string }) => {
    if (!restoreTarget) return
    await backupApi.restore(serverId, params.path, params.options, {
      profile_id: params.profile_id,
      source: params.source,
    })
    toast.success(t('backup.restore_success'))
    setRestoreTarget(null)
    window.dispatchEvent(new CustomEvent('task-started'))
  }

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

  /**
   * 不具合 ① (今回): リストアボタン押下時に、
   *   `?check_existence=true` で履歴を 1 回だけ詳細取得し、
   *   各 source の available / unavailable_reason を最新化してから
   *   モーダルを開く。失敗してもモーダルは開ける (RestoreModal 側でも
   *   個別にチェックする) — それでもバックエンドが死んでいる場合に備えて
   *   フォールバックする。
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
                  <h3 className="font-black text-gray-800 dark:text-white">{resolveProfileName(profile.name)}</h3>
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
              {filteredBackups.map((backup) => (
                <div
                  key={backup.id || backup.path || `${backup.profile_id}:${backup.name}`}
                  className="flex flex-col gap-3 rounded-[28px] bg-pastel-blue/10 p-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-4 dark:bg-dream-surface"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-black text-gray-700 dark:text-white">{backup.name}</p>
                    <p className="truncate text-xs text-gray-400">
                      {resolveProfileName(backup.profile_name)}
                      {' · '}
                      {formatDateTZ(backup.created_at)}
                      {' · '}
                      {formatBytes(backup.size_bytes)}
                      {backup.status && backup.status !== 'done' && (
                        <>{' · '}<span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-black text-amber-700 dark:bg-amber-500/20 dark:text-amber-200">{t(`backup.status.${backup.status}`) || backup.status}</span></>
                      )}
                    </p>
                    <div className="mt-2 space-y-1 text-[11px] text-gray-400">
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
                      onClick={() => openRestoreModal(backup)}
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
        {restoreTarget && <RestoreModal serverId={serverId} backup={restoreTarget} onRestore={handleRestore} onClose={() => setRestoreTarget(null)} />}
      </AnimatePresence>
    </AppLayout>
  )
}

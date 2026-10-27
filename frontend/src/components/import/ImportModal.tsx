'use client'
/**
 * [今回追加: インポート刷新 Part 06] 新 ImportModal (REQ-021/022/025)。
 *
 * 全体編 §F-3 / パート 06 P4-3 の確定仕様どおり:
 *   - タブ「アップロード / 既存サーバー登録」。
 *   - D&D (archive / folder) とファイル/フォルダピッカー。
 *   - 選択後プリチェック (POST /sessions) → 即バックグラウンドアップロード開始。
 *   - サーバー名・ポート・メモリは自動入力 + 編集可 (名前変更は 500ms デバウンス
 *     PATCH、409 競合は即時表示・自動改名しない。REQ-013)。
 *   - 容量 (必要/空き/安全余裕) 表示。
 *   - 「インポートする」はアップロード開始ではなく最終確定 (commit) ボタン。
 *     アップロード完了前に押下済みなら完了と同時に Phase 4 へ自動移行し、
 *     未押下で完了なら commit_pending 待機表示となる (REQ-006)。
 *   - 閉じても処理はバックグラウンド継続 (通知センター / TaskOverlay で追跡可)。
 *   - EULA 未同意時のみ確認 UI。失敗時は安定エラーコード + i18n 説明 + 詳細。
 *   - 完了時は変更一覧 (sanitized / skipped / warnings) を確認できる。
 *   - beforeunload はアップロード途中で選択内容・再開情報を失う場合に限定。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  AlertTriangle, CheckCircle2, FolderOpen, FolderUp, HardDriveDownload,
  Loader2, Upload, X,
} from 'lucide-react'
import toast from 'react-hot-toast'

import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import McVersionSelector from '@/components/server/McVersionSelector'
import {
  collectDropEntries, collectPickerEntries, buildFolderManifest,
  uploadArchiveChunks, uploadFolderFiles,
  UploadSourceChangedError, type FolderEntry,
} from '@/lib/importUpload'
import { useImportSession } from './useImportSession'
import LocalServerDirectoryPicker from './LocalServerDirectoryPicker'

const INPUT_CLS = 'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'
const TERMINAL = ['completed', 'failed', 'cancelled', 'expired']
const ACTIVE = ['created', 'uploading', 'extracting', 'processing', 'registering', 'commit_pending']

function CompletedMessage({ session }: { session: any }) {
  const { t } = useI18n()
  const [port, setPort] = useState<number | null>(session.assigned_port)
  useEffect(() => {
    if (!port && session.server_id) {
      serverApi.get(session.server_id).then(res => {
        if (res.data?.port) setPort(res.data.port)
      }).catch(() => {})
    }
  }, [port, session.server_id])
  
  return (
    <>{t('notif.import_completed', { name: session.display_name || session.target_server_name, port: port ?? '' })}</>
  )
}

interface Props { onClose: () => void; onImported: () => void }

export default function ImportModal({ onClose, onImported }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'upload' | 'local'>('upload')
  const [kind, setKind] = useState<'archive' | 'folder'>('archive')
  const [archiveFile, setArchiveFile] = useState<File | null>(null)
  const [folderEntries, setFolderEntries] = useState<FolderEntry[]>([])
  const [dragOver, setDragOver] = useState(false)
  const [processingFiles, setProcessingFiles] = useState(false)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [limits, setLimits] = useState<{ chunk_size_bytes: number; folder_parallel: number } | null>(null)
  const [storage, setStorage] = useState<{ free_bytes: number; required_bytes: number; sufficient: boolean } | null>(null)
  const [form, setForm] = useState({ name: '', display_name: '', server_type: 'vanilla', mc_version: '', max_memory: '2G', min_memory: '1G', port: '', port_secondary: '' })
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [error, setError] = useState<{ code: string; i18nKey: string; params: Record<string, any> } | null>(null)
  const [showDetail, setShowDetail] = useState(false)
  const [uploading, setUploading] = useState(false)
  const uploadStarted = useRef(false)
  const userTouchedServerType = useRef(false)
  const lastSyncedDetectedType = useRef('')
  const { session, busy, patchError, clearPatchError, patchSession, flushPatch, commitSession, cancelSession, refresh } = useImportSession(sessionId)

  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)
  const status = session?.status || ''
  const eulaKnown = Boolean(session?.config?.eula_accepted)
  const warnings: any[] = useMemo(() => (Array.isArray(session?.config?.warnings) ? session!.config.warnings : []), [session])
  const sanitized: any[] = useMemo(() => (Array.isArray(session?.config?.sanitized) ? session!.config.sanitized : []), [session])

  // セッション作成応答の値でフォームを自動入力 (編集可。REQ-021)
  // detected_type / server_type が返った場合は getCategoryByServerType() で親カテゴリも連動する
  const applyCreateResponse = useCallback((data: any) => {
    if (data.limits) setLimits(data.limits)
    if (data.storage) setStorage(data.storage)

    const newName = data.suggested_name || data.target_server_name
    const newPort = data.suggested_port ?? data.assigned_port
    const detectedType =
      data.server_type ||
      data.detected_type ||
      data.config?.server_type ||
      data.config?.detected_type
    const detectedVersion =
      data.mc_version ||
      data.detected_version ||
      data.config?.mc_version ||
      data.config?.detected_version

    if (detectedType) {
      getCategoryByServerType(detectedType)
      lastSyncedDetectedType.current = String(detectedType)
    }

    setForm((f) => ({
      ...f,
      name: newName || f.name,
      display_name: data.display_name || newName || f.display_name,
      server_type: detectedType || f.server_type,
      mc_version: detectedVersion || f.mc_version,
      port: newPort != null ? String(newPort) : f.port,
      port_secondary: data.port_secondary != null ? String(data.port_secondary) : f.port_secondary,
    }))
  }, [])

  // バックエンドの非同期検査で config.detected_type / config.server_type が判明した際にも連動
  useEffect(() => {
    if (userTouchedServerType.current || !session?.config) return
    const detectedType = session.config.detected_type || session.config.server_type
    const detectedVer = session.config.detected_version || session.config.mc_version
    if (detectedType && String(detectedType) !== lastSyncedDetectedType.current) {
      getCategoryByServerType(detectedType)
      lastSyncedDetectedType.current = String(detectedType)
      setForm((f) => ({
        ...f,
        server_type: String(detectedType),
        mc_version: detectedVer ? String(detectedVer) : f.mc_version,
      }))
    }
  }, [session?.config])

  const handleError = useCallback((e: any) => {
    const detail = e?.response?.data?.detail
    if (e instanceof UploadSourceChangedError) {
      setError({ code: 'IMPORT_SOURCE_CHANGED', i18nKey: 'api.import.source_changed', params: {} })
    } else if (detail && typeof detail === 'object' && detail.code) {
      setError({ code: detail.code, i18nKey: detail.i18n_key, params: detail.params || {} })
    } else {
      logger.error('Import upload error', e)
      setError({ code: 'IMPORT_INTERNAL', i18nKey: 'api.import.internal_error', params: {} })
    }
  }, [])

  // アップロード本体 (選択直後にバックグラウンドで開始。失敗時はエラー表示のみ)
  const startUpload = useCallback(async (id: string, file: File | null, entries: FolderEntry[], lim: { chunk_size_bytes: number; folder_parallel: number }) => {
    if (uploadStarted.current) return
    uploadStarted.current = true
    setUploading(true)
    try {
      if (file) {
        const st = await serverApi.importGetSession(id)
        const next = Number(st.data?.resume?.next_chunk_index ?? 0)
        await uploadArchiveChunks(id, file, lim.chunk_size_bytes, next)
      } else {
        const st = await serverApi.importGetSession(id)
        const received: string[] = st.data?.resume?.received_files || []
        await uploadFolderFiles(id, entries, lim.folder_parallel, received)
      }
      await refresh()
    } catch (e: any) {
      handleError(e)
    } finally {
      setUploading(false)
    }
  }, [handleError, refresh])

  // 選択 → プリチェック (セッション作成) → 即アップロード開始。
  // 選び直し時は旧セッションを DELETE して新規開始する (旧受信データを流用しない)。
  const selectSource = useCallback(async (file: File | null, entries: FolderEntry[]) => {
    setError(null)
    clearPatchError()
    userTouchedServerType.current = false
    lastSyncedDetectedType.current = ''
    if (sessionId) {
      try { await serverApi.importCancel(sessionId) } catch { /* 旧セッションの破棄失敗は致命的でない */ }
      setSessionId(null)
      setStorage(null)
      setLimits(null)
      uploadStarted.current = false
    }
    try {
      let res
      if (file) {
        res = await serverApi.importCreateSession({ import_type: 'archive', file_name: file.name, total_bytes: file.size })
      } else {
        res = await serverApi.importCreateSession({ import_type: 'folder', manifest: buildFolderManifest(entries) })
      }
      const data = res.data
      setSessionId(data.id)
      applyCreateResponse(data)
      void startUpload(data.id, file, entries, data.limits)
    } catch (e: any) {
      handleError(e)
    }
  }, [sessionId, applyCreateResponse, startUpload, handleError, clearPatchError])

  // 失われたセッションの復帰 (REQ-021)
  useEffect(() => {
    if (!sessionId) {
      serverApi.importListSessions({ limit: 5 })
        .then(res => {
          if (res.data.items && res.data.items.length > 0) {
            const active = res.data.items.find((s: any) => ['created', 'uploading', 'commit_pending'].includes(s.status))
            if (active) {
              setSessionId(active.id)
              applyCreateResponse(active)
            }
          }
        })
        .catch((err) => logger.warn('Failed to fetch active import sessions', err))
    }
  }, [sessionId, applyCreateResponse])

  const onDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    setProcessingFiles(true)
    await new Promise(r => setTimeout(r, 50)) // 描画ループを回すための微小ウェイト
    try {
      if (kind === 'archive') {
        const f = e.dataTransfer.files?.[0]
        if (f) { setArchiveFile(f); setFolderEntries([]); await selectSource(f, []) }
      } else {
        const entries = await collectDropEntries(e.dataTransfer)
        if (entries.length > 0) { setFolderEntries(entries); setArchiveFile(null); await selectSource(null, entries) }
      }
    } finally {
      setProcessingFiles(false)
    }
  }, [kind, selectSource])

  // beforeunload はアップロード途中 (選択内容・再開情報を失う) のみ限定使用 (REQ-021)
  useEffect(() => {
    const active = sessionId != null && ACTIVE.includes(status) && status !== 'commit_pending'
    if (!active) return
    const handler = (e: BeforeUnloadEvent) => { e.preventDefault() }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [sessionId, status])

  // 完了時は通知センターとサーバー一覧を即時更新
  useEffect(() => {
    if (status === 'completed' || status === 'failed') {
      refreshNotificationsNow()
      window.dispatchEvent(new CustomEvent('task-started'))
      if (status === 'completed') {
        onImported()
        // 完了表示を2秒見せた後に自動で閉じる
        const t = setTimeout(() => onClose(), 2000)
        return () => clearTimeout(t)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status])

  const patchField = (patch: Record<string, any>) => { if (sessionId && !TERMINAL.includes(status)) patchSession(patch) }

  const handleCommit = async () => {
    if (!sessionId) return
    try {
      await flushPatch()
      await commitSession(eulaKnown || eulaChecked)
    } catch (e: any) {
      handleError(e)
    }
  }

  const handleLocalSubmit = async () => {
    // 既存サーバー登録タブ: orphan 登録 (POST /api/v1/import/local)
    try {
      const path = (form as any)._local_path || form.name
      await serverApi.importLocalCreate({
        import_type: 'orphan', path,
        target_server_name: form.name || undefined,
        server_type: form.server_type, mc_version: form.mc_version || undefined,
        assigned_port: form.port ? Number(form.port) : undefined,
        max_memory: isBedrock ? undefined : form.max_memory,
        min_memory: isBedrock ? undefined : form.min_memory,
        eula_accepted: eulaChecked,
      })
      toast.success(t('servers.import_success'))
      refreshNotificationsNow()
      onImported(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.import_error'), t))
    }
  }

  const commitLabel = uploading ? t('import.commit_uploading') : t('import.commit_button')
  const showCommitPending = status === 'commit_pending'

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={() => {
            if (['created', 'uploading'].includes(status)) {
              toast.success(t('import.bg_continue_toast'))
            }
            onClose()
          }} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface" aria-label={t('common.close')}><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-2">{t('import.title')}</h2>
        <p className="text-sm text-gray-400 mb-5">{t('import.desc')}</p>

        <div className="flex gap-2 mb-5 p-1 bg-pastel-blue/10 rounded-2xl">
          {(['upload', 'local'] as const).map((m) => (
            <button key={m} onClick={() => setTab(m)}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl font-bold text-sm transition-all ${tab === m ? 'bg-white dark:bg-dream-surface shadow-btn text-gray-700 dark:text-white' : 'text-gray-400 hover:text-gray-600'}`}>
              {m === 'upload' ? <><Upload size={14} /> {t('import.tab_upload')}</> : <><FolderOpen size={14} /> {t('import.tab_local')}</>}
            </button>
          ))}
        </div>

        {tab === 'upload' && (
          <div className="space-y-4">
            <div className="flex gap-2">
              {(['archive', 'folder'] as const).map((k) => (
                <button key={k} type="button" onClick={() => setKind(k)}
                  className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl border-2 text-sm font-bold transition-colors ${kind === k ? 'border-pastel-blue bg-pastel-blue/10 text-gray-700 dark:text-white' : 'border-gray-200 dark:border-dream-border text-gray-400'}`}>
                  {k === 'archive' ? <><Upload size={14} /> {t('import.kind_archive')}</> : <><FolderUp size={14} /> {t('import.kind_folder')}</>}
                </button>
              ))}
            </div>

            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => { void onDrop(e) }}
              className={`rounded-2xl border-2 border-dashed p-6 text-center transition-colors ${dragOver ? 'border-pastel-blue bg-pastel-blue/20' : 'border-gray-300 dark:border-dream-border'}`}>
              <p className="text-sm font-bold text-gray-500 dark:text-gray-300 mb-1">
                {kind === 'archive' ? t('import.drop_archive') : t('import.drop_folder')}
              </p>
              <p className="text-xs text-gray-400 mb-3">
                {processingFiles ? (
                  <span className="flex items-center justify-center gap-2 text-pastel-blue">
                    <Loader2 size={14} className="animate-spin" /> {t('common.loading')}
                  </span>
                ) : kind === 'archive' && archiveFile ? archiveFile.name
                  : kind === 'folder' && folderEntries.length > 0 ? t('import.folder_selected', { count: folderEntries.length })
                  : t('import.drop_or_pick')}
              </p>
              {kind === 'archive' ? (
                <label className={`btn-puffy inline-flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 ${processingFiles ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}>
                  <Upload size={14} /> {t('import.pick_file')}
                  <input type="file" className="hidden" accept=".zip,.7z,.tar,.tar.gz,.tgz,.tar.bz2,.tar.xz" disabled={processingFiles}
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) { setArchiveFile(f); setFolderEntries([]); void selectSource(f, []) } }} />
                </label>
              ) : (
                <label className={`btn-puffy inline-flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 ${processingFiles ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}`}>
                  <FolderUp size={14} /> {t('import.pick_folder')}
                  <input type="file" className="hidden" multiple disabled={processingFiles}
                    // @ts-expect-error webkitdirectory は React の型定義に無い非標準属性
                    webkitdirectory=""
                    onChange={async (e) => {
                      if (!e.target.files?.length) return
                      setProcessingFiles(true)
                      await new Promise(r => setTimeout(r, 50))
                      try {
                        const es = collectPickerEntries(e.target.files)
                        if (es.length) { setFolderEntries(es); setArchiveFile(null); await selectSource(null, es) }
                      } finally {
                        setProcessingFiles(false)
                      }
                    }} />
                </label>
              )}
            </div>

            {storage && (
              <div className={`rounded-xl px-3 py-2.5 text-xs font-semibold ${storage.sufficient ? 'bg-pastel-green/20 text-gray-600 dark:text-gray-300' : 'bg-red-50 dark:bg-red-900/20 text-red-500'}`}>
                {t('import.storage_line', { required: formatBytes(storage.required_bytes), free: formatBytes(storage.free_bytes), margin: formatBytes(64 * 1024 * 1024) })}
              </div>
            )}

            {sessionId && session && (
              <div className="space-y-3">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_name')} *</label>
                    <input value={form.name} className={INPUT_CLS}
                      onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, name: v })); patchField({ target_server_name: v }) }} />
                  </div>
                  <div>
                    <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.display_name')}</label>
                    <input value={form.display_name} className={INPUT_CLS}
                      onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, display_name: v })); patchField({ display_name: v }) }} />
                  </div>
                </div>
                <ServerCategoryAppSelector
                  value={form.server_type}
                  onChange={(nextType) => {
                    userTouchedServerType.current = true
                    setForm((f) => ({ ...f, server_type: nextType, mc_version: '' }))
                    patchField({ server_type: nextType })
                  }}
                />
                <McVersionSelector
                  value={form.mc_version}
                  serverType={form.server_type}
                  onChange={(v) => {
                    setForm((f) => ({ ...f, mc_version: v }))
                    patchField({ mc_version: v })
                  }}
                  showSnapshot={showSnapshot}
                  setShowSnapshot={setShowSnapshot}
                  onLoadingChange={setVersionsLoading}
                />
                <div className={`grid gap-3 ${isBedrock ? 'grid-cols-2' : isProxy ? 'grid-cols-3' : 'grid-cols-4'}`}>
                  {!isBedrock && <>
                    <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.max_memory')}</label>
                      <input value={form.max_memory} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, max_memory: v })); patchField({ max_memory: v }) }} /></div>
                    <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.min_memory')}</label>
                      <input value={form.min_memory} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, min_memory: v })); patchField({ min_memory: v }) }} /></div>
                  </>}
                  <div><label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv4') : t('servers.port')}</label>
                    <input type="number" value={form.port} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, port: v })); patchField({ assigned_port: v ? Number(v) : undefined }) }} /></div>
                  {!isProxy && (
                    <div><label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv6') : t('servers.query_port')}</label>
                      <input type="number" value={form.port_secondary} className={INPUT_CLS} onChange={(e) => { const v = e.target.value; setForm((f) => ({ ...f, port_secondary: v })); patchField({ port_secondary: v ? Number(v) : undefined }) }} /></div>
                  )}
                </div>
                {isBedrock && <p className="text-xs text-gray-400">{t('servers.memory_not_required_bedrock')}</p>}
                {patchError && (
                  <div className="rounded-xl px-3 py-2.5 bg-red-50 dark:bg-red-900/20 text-red-500 text-sm font-semibold">
                    {t(patchError.i18nKey, patchError.params)} ({patchError.code})
                  </div>
                )}

                <div className="space-y-1">
                  <div className="flex items-center justify-between text-xs font-bold text-gray-500 dark:text-gray-300">
                    <span>{t(`import.status_${status || 'created'}`) || status}</span>
                    <span>{Math.max(0, Math.min(100, session.progress?.overall_percent ?? 0))}%</span>
                  </div>
                  <div className="relative h-2 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg">
                    <div className="h-full rounded-full bg-gradient-to-r from-pastel-blue to-pastel-pink transition-all"
                      style={{ width: `${Math.max(0, Math.min(100, session.progress?.overall_percent ?? 0))}%` }} />
                  </div>
                  {session.progress?.bytes_per_sec != null && (
                    <p className="text-[10px] text-gray-400">
                      {t('import.speed', { speed: formatBytes(session.progress.bytes_per_sec) })}
                      {session.progress.eta_seconds != null && (
                        <> · {t('tasks.eta_label')} {
                          session.progress.eta_seconds < 60
                            ? t('tasks.eta_seconds', { seconds: session.progress.eta_seconds })
                            : session.progress.eta_seconds < 3600
                            ? t('tasks.eta_minutes', { minutes: Math.floor(session.progress.eta_seconds / 60), seconds: session.progress.eta_seconds % 60 })
                            : t('tasks.eta_hours', { hours: Math.floor(session.progress.eta_seconds / 3600), minutes: Math.floor((session.progress.eta_seconds % 3600) / 60) })
                        }</>
                      )}
                    </p>
                  )}
                </div>

                {showCommitPending && (
                  <div className="rounded-xl px-3 py-2.5 bg-pastel-yellow/40 text-xs font-bold text-gray-600 dark:text-gray-200">
                    {t('import.commit_pending')}
                  </div>
                )}
                {(warnings.length > 0 || sanitized.length > 0) && (
                  <div className="rounded-xl border border-pastel-blue/30 p-3 text-xs">
                    <button type="button" onClick={() => setShowDetail((v) => !v)} className="font-bold text-gray-600 dark:text-gray-300">
                      {t('import.warnings_title')} ({warnings.length + sanitized.length})
                    </button>
                    {showDetail && (
                      <ul className="mt-2 space-y-1 text-gray-500 dark:text-gray-400 max-h-32 overflow-y-auto">
                        {sanitized.map((s, i) => <li key={`s${i}`}>{t('import.renamed_entry', { from: s.from, to: s.to })}</li>)}
                        {warnings.map((w, i) => <li key={`w${i}`}>[{w.code}] {w.path}</li>)}
                      </ul>
                    )}
                  </div>
                )}

                {status === 'completed' && (
                  <div className="flex items-center gap-2 rounded-xl bg-pastel-green/30 px-3 py-2.5 text-sm font-bold text-gray-700 dark:text-gray-200">
                    <CheckCircle2 size={16} className="text-green-500" />
                    <CompletedMessage session={session} />
                  </div>
                )}
                {status === 'failed' && session.error && (
                  <div className="rounded-xl bg-red-50 dark:bg-red-900/20 px-3 py-2.5 text-sm text-red-500 font-semibold">
                    {t(session.error.i18n_key, session.error.params)} ({session.error.code})
                  </div>
                )}

                {!eulaKnown && status !== 'completed' && (
                  <label className="flex items-start gap-3 rounded-xl border-2 border-pastel-yellow bg-pastel-yellow/20 p-3 cursor-pointer">
                    <input type="checkbox" checked={eulaChecked} onChange={(e) => setEulaChecked(e.target.checked)} className="mt-0.5 w-4 h-4 rounded" />
                    <span className="text-xs font-semibold text-gray-600 dark:text-gray-300">{t('import.eula_confirm')}</span>
                  </label>
                )}

                {!TERMINAL.includes(status) && (
                  <div className="flex gap-3">
                    <button type="button" onClick={() => {
                        if (['created', 'uploading'].includes(status)) {
                          toast.success(t('import.bg_continue_toast'))
                        }
                        onClose()
                      }}
                      className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors text-sm">
                      {t('import.close_background')}
                    </button>
                    <motion.button type="button" whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
                      disabled={busy || versionsLoading || (!eulaKnown && !eulaChecked)}
                      onClick={handleCommit}
                      className="flex-1 btn-puffy py-3 font-black text-gray-700 disabled:opacity-70 flex items-center justify-center gap-2 text-sm">
                      {busy ? <Loader2 size={15} className="animate-spin" /> : <HardDriveDownload size={15} />}
                      {commitLabel}
                    </motion.button>
                  </div>
                )}
                {status !== 'completed' && (
                  <button type="button" disabled={busy} onClick={async () => {
                      await cancelSession()
                      setSessionId(null)
                      setArchiveFile(null)
                      setFolderEntries([])
                      setUploading(false)
                      setError(null)
                    }}
                    className="w-full py-2.5 rounded-2xl border-2 border-transparent disabled:opacity-50 hover:border-gray-200 dark:hover:border-dream-border font-bold text-gray-400 hover:text-gray-500 transition-colors text-sm">
                    {t('import.discard_session')}
                  </button>
                )}
              </div>
            )}
            {!session && uploading && <div className="flex items-center gap-2 text-sm text-gray-400"><Loader2 size={14} className="animate-spin" /> {t('import.creating_session')}</div>}
            {error && (
              <div className="rounded-xl bg-red-50 dark:bg-red-900/20 px-3 py-2.5 text-sm text-red-500 font-semibold">
                <AlertTriangle size={14} className="inline mr-1" /> {t(error.i18nKey, error.params)} ({error.code})
              </div>
            )}
          </div>
        )}

        {tab === 'local' && (
          <div className="space-y-4">
            <p className="text-xs text-gray-400">{t('import.local_desc')}</p>
            <LocalServerDirectoryPicker
              selectedPath={(form as any)._local_path}
              onSelect={(dir) => setForm((f) => ({ ...f, name: dir.name, _local_path: dir.path } as any))}
            />
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('import.local_path')} *</label>
              <input
                className={INPUT_CLS}
                placeholder="my-server"
                value={(form as any)._local_path ?? form.name}
                onChange={(e) => setForm((f) => ({ ...f, name: e.target.value, _local_path: e.target.value } as any))}
              />
            </div>
            <ServerCategoryAppSelector
              value={form.server_type}
              onChange={(nextType) => setForm((f) => ({ ...f, server_type: nextType, mc_version: '' }))}
            />
            <McVersionSelector
              value={form.mc_version}
              serverType={form.server_type}
              onChange={(v) => setForm((f) => ({ ...f, mc_version: v }))}
              showSnapshot={showSnapshot}
              setShowSnapshot={setShowSnapshot}
              onLoadingChange={setVersionsLoading}
            />
            <motion.button type="button" whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
              disabled={!form.name.trim() || versionsLoading}
              onClick={handleLocalSubmit}
              className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70 flex items-center justify-center gap-2">
              <HardDriveDownload size={17} /> {t('import.commit_button')}
            </motion.button>
          </div>
        )}
      </motion.div>
    </motion.div>
  )
}

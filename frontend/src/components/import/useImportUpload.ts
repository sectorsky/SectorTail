/**
 * EN: Custom hook managing archive/folder upload import session lifecycle and isolated upload form state.
 * JA: アーカイブおよびフォルダのアップロードインポートセッションと独立したフォーム状態を管理するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import {
  buildFolderManifest,
  collectDropEntries,
  collectPickerEntries,
  uploadArchiveChunks,
  uploadFolderFiles,
  UploadSourceChangedError,
  type FolderEntry,
} from '@/lib/importUpload'
import { useImportSession } from './useImportSession'

export const TERMINAL_IMPORT_STATES = ['completed', 'failed', 'cancelled', 'expired']
const ACTIVE_IMPORT_STATES = ['created', 'uploading', 'extracting', 'processing', 'registering', 'commit_pending']

export interface UploadImportFormState {
  name: string
  display_name: string
  server_type: string
  mc_version: string
  max_memory: string
  min_memory: string
  port: string
  port_secondary: string
}

const DEFAULT_UPLOAD_FORM: UploadImportFormState = {
  name: '',
  display_name: '',
  server_type: 'vanilla',
  mc_version: '',
  max_memory: '2G',
  min_memory: '1G',
  port: '',
  port_secondary: '',
}

export function useImportUpload({
  onClose,
  onImported,
  t,
}: {
  onClose: () => void
  onImported: () => void
  t: (key: string, params?: Record<string, any>) => string
}) {
  const [kind, setKind] = useState<'archive' | 'folder'>('archive')
  const [archiveFile, setArchiveFile] = useState<File | null>(null)
  const [folderEntries, setFolderEntries] = useState<FolderEntry[]>([])
  const [dragOver, setDragOver] = useState(false)
  const [processingFiles, setProcessingFiles] = useState(false)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [limits, setLimits] = useState<{ chunk_size_bytes: number; folder_parallel: number } | null>(null)
  const [storage, setStorage] = useState<{ free_bytes: number; required_bytes: number; sufficient: boolean } | null>(null)
  const [form, setForm] = useState<UploadImportFormState>(DEFAULT_UPLOAD_FORM)
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [error, setError] = useState<{ code: string; i18nKey: string; params: Record<string, any> } | null>(null)
  const [showDetail, setShowDetail] = useState(false)
  const [uploading, setUploading] = useState(false)

  const uploadStarted = useRef(false)
  const userTouchedServerType = useRef(false)
  const lastSyncedDetectedType = useRef('')

  const {
    session,
    busy,
    patchError,
    clearPatchError,
    patchSession,
    flushPatch,
    commitSession,
    cancelSession,
    refresh,
  } = useImportSession(sessionId)

  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)
  const status = session?.status || ''
  const eulaKnown = Boolean(session?.config?.eula_accepted)
  const warnings: any[] = useMemo(() => (Array.isArray(session?.config?.warnings) ? session!.config.warnings : []), [session])
  const sanitized: any[] = useMemo(() => (Array.isArray(session?.config?.sanitized) ? session!.config.sanitized : []), [session])

  const applyCreateResponse = useCallback((data: any) => {
    if (data.limits) setLimits(data.limits)
    if (data.storage) setStorage(data.storage)

    const newName = data.suggested_name || data.target_server_name
    const newPort = data.suggested_port ?? data.assigned_port
    const detectedType = data.server_type || data.detected_type || data.config?.server_type || data.config?.detected_type
    const detectedVersion = data.mc_version || data.detected_version || data.config?.mc_version || data.config?.detected_version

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

  const startUpload = useCallback(async (id: string, file: File | null, entries: FolderEntry[], lim: { chunk_size_bytes: number; folder_parallel: number }) => {
    if (uploadStarted.current) return
    uploadStarted.current = true
    setUploading(true)
    try {
      const st = await serverApi.importGetSession(id)
      if (file) {
        const next = Number(st.data?.resume?.next_chunk_index ?? 0)
        await uploadArchiveChunks(id, file, lim.chunk_size_bytes, next)
      } else {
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

  const selectSource = useCallback(async (file: File | null, entries: FolderEntry[]) => {
    setError(null)
    clearPatchError()
    userTouchedServerType.current = false
    lastSyncedDetectedType.current = ''
    if (sessionId) {
      try { await serverApi.importCancel(sessionId) } catch { /* ignore stale session cancellation failure */ }
      setSessionId(null)
      setStorage(null)
      setLimits(null)
      uploadStarted.current = false
    }
    try {
      const res = file
        ? await serverApi.importCreateSession({ import_type: 'archive', file_name: file.name, total_bytes: file.size })
        : await serverApi.importCreateSession({ import_type: 'folder', manifest: buildFolderManifest(entries) })
      const data = res.data
      setSessionId(data.id)
      applyCreateResponse(data)
      void startUpload(data.id, file, entries, data.limits)
    } catch (e: any) {
      handleError(e)
    }
  }, [sessionId, applyCreateResponse, startUpload, handleError, clearPatchError])

  useEffect(() => {
    if (!sessionId) {
      serverApi.importListSessions({ limit: 5 })
        .then(res => {
          const active = (res.data.items || []).find((s: any) => ['created', 'uploading', 'commit_pending'].includes(s.status))
          if (active) {
            setSessionId(active.id)
            applyCreateResponse(active)
          }
        })
        .catch((err) => logger.warn('Failed to fetch active import sessions', err))
    }
  }, [sessionId, applyCreateResponse])

  const onDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    setProcessingFiles(true)
    await new Promise(r => setTimeout(r, 50))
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

  const onPickFolder = useCallback(async (fileList: FileList) => {
    setProcessingFiles(true)
    await new Promise(r => setTimeout(r, 50))
    try {
      const es = collectPickerEntries(fileList)
      if (es.length) { setFolderEntries(es); setArchiveFile(null); await selectSource(null, es) }
    } finally {
      setProcessingFiles(false)
    }
  }, [selectSource])

  useEffect(() => {
    const active = sessionId != null && ACTIVE_IMPORT_STATES.includes(status) && status !== 'commit_pending'
    if (!active) return
    const handler = (e: BeforeUnloadEvent) => { e.preventDefault() }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [sessionId, status])

  useEffect(() => {
    if (status === 'completed' || status === 'failed') {
      refreshNotificationsNow()
      window.dispatchEvent(new CustomEvent('task-started'))
      if (status === 'completed') {
        onImported()
        const timer = setTimeout(() => onClose(), 2000)
        return () => clearTimeout(timer)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status])

  const patchField = (patch: Record<string, any>) => {
    if (sessionId && !TERMINAL_IMPORT_STATES.includes(status)) patchSession(patch)
  }

  const handleCommit = async () => {
    if (!sessionId) return
    try {
      await flushPatch()
      await commitSession(isProxy || eulaKnown || eulaChecked)
    } catch (e: any) {
      handleError(e)
    }
  }

  const handleDiscard = async () => {
    await cancelSession()
    setSessionId(null)
    setArchiveFile(null)
    setFolderEntries([])
    setForm(DEFAULT_UPLOAD_FORM)
    setEulaChecked(false)
    setUploading(false)
    setError(null)
  }

  const handleBackgroundClose = () => {
    if (['created', 'uploading'].includes(status)) {
      toast.success(t('import.bg_continue_toast'))
    }
    onClose()
  }

  return {
    kind, setKind, archiveFile, setArchiveFile, folderEntries, setFolderEntries,
    dragOver, setDragOver, processingFiles, sessionId, limits, storage,
    form, setForm, showSnapshot, setShowSnapshot, versionsLoading, setVersionsLoading,
    eulaChecked, setEulaChecked, error, showDetail, setShowDetail, uploading,
    session, busy, patchError, isBedrock, isProxy, status, eulaKnown, warnings, sanitized,
    userTouchedServerType, selectSource, onDrop, onPickFolder, patchField,
    handleCommit, handleDiscard, handleBackgroundClose,
  }
}

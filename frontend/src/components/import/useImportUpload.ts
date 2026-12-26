// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: State of the upload screens: the session being edited, its settings, and either an archive sent from here or the
 *     folder upload that keeps running outside the screen.
 * JA: アップロード画面の状態。編集中のセッションとその設定に加え、この画面から送る圧縮ファイル、または画面の外で動き
 *     続けるフォルダのアップロードを扱う。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { serverApi } from '@/lib/api'
import {
  chooseFolder, getFolderUpload, markFolderCommitted, pauseFolderUpload, resetFolderUpload, toUploadError, type UploadError,
} from '@/lib/import/folderUpload'
import type { FolderSource } from '@/lib/import/folderScan'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'
import { uploadArchiveChunks, UploadSourceChangedError } from '@/lib/importUpload'
import { DEFAULT_UPLOAD_FORM, mergeUploadFormFromSessionData, type UploadImportFormState } from './importUploadHelpers'
import { useFolderUpload } from './useFolderUpload'
import { useImportSession } from './useImportSession'

export const TERMINAL_IMPORT_STATES = ['completed', 'failed', 'cancelled', 'expired']
const RECEIVING_STATES = ['created', 'uploading', 'interrupted']

export function useImportUpload({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const folder = useFolderUpload()
  const [kind, setKind] = useState<'archive' | 'folder'>(folder.phase === 'idle' ? 'archive' : 'folder')
  const [archiveFile, setArchiveFile] = useState<File | null>(null)
  const [archiveSessionId, setArchiveSessionId] = useState<string | null>(null)
  /** EN: An earlier folder upload that this tab is not sending. JA: このタブでは送信していない、以前のフォルダのアップロード。 */
  const [unfinished, setUnfinished] = useState<any>(null)
  const [storage, setStorage] = useState<{ free_bytes: number; required_bytes: number; sufficient: boolean } | null>(null)
  const [form, setForm] = useState<UploadImportFormState>(DEFAULT_UPLOAD_FORM)
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [error, setError] = useState<UploadError | null>(null)
  const [sendingArchive, setSendingArchive] = useState(false)
  const userTouchedServerType = useRef(false)
  const lastSyncedDetectedType = useRef('')

  const sessionId: string | null = folder.session?.id ?? archiveSessionId
  const { session, busy, patchError, clearPatchError, patchSession, flushPatch, commitSession, cancelSession, refresh } = useImportSession(sessionId)
  const status = session?.status || ''
  const isProxy = isProxyServerType(form.server_type)
  const eulaKnown = Boolean(session?.config?.eula_accepted)

  const applyResponse = useCallback((data: any) => {
    if (data.storage) setStorage(data.storage)
    const detected = data.server_type || data.config?.server_type
    if (detected) lastSyncedDetectedType.current = String(detected)
    setForm((current) => mergeUploadFormFromSessionData(current, data))
  }, [])

  useEffect(() => {
    if (folder.session) applyResponse(folder.session)
  }, [folder.session, applyResponse])

  useEffect(() => {
    if (userTouchedServerType.current || !session?.config) return
    const type = String(session.config.detected_type || session.config.server_type || '')
    if (!type || type === lastSyncedDetectedType.current) return
    lastSyncedDetectedType.current = type
    const version = String(session.config.detected_version || session.config.mc_version || '')
    setForm((current) => ({
      ...current,
      server_type: type,
      mc_version: version || current.mc_version,
      java_version: String(session.config.java_version || getRecommendedJava(version || current.mc_version, type)),
    }))
  }, [session?.config])

  useEffect(() => {
    if (sessionId) return
    let active = true
    serverApi.importListSessions({ limit: 5 })
      .then((res) => {
        const found = (res.data.items || []).find((item: any) => (
          item.status === 'commit_pending' || RECEIVING_STATES.includes(item.status)
        ) && ['archive', 'folder'].includes(item.import_type))
        if (!active || !found || getFolderUpload().phase !== 'idle') return
        setKind(found.import_type)
        if (found.import_type === 'folder' && !found.upload_complete) setUnfinished(found)
        else {
          setArchiveSessionId(found.id)
          applyResponse(found)
        }
      })
      .catch((err) => logger.warn('Failed to fetch active import sessions', err))
    return () => { active = false }
  }, [sessionId, applyResponse])

  const startOver = useCallback(() => {
    setError(null)
    clearPatchError()
    setStorage(null)
    setUnfinished(null)
    userTouchedServerType.current = false
    lastSyncedDetectedType.current = ''
  }, [clearPatchError])

  const selectFolder = (source: FolderSource) => {
    const resume = unfinished
    startOver()
    void chooseFolder(source, resume)
  }

  const selectArchive = async (file: File) => {
    startOver()
    if (sessionId) await serverApi.importCancel(sessionId).catch(() => undefined)
    setArchiveFile(file)
    setSendingArchive(true)
    try {
      const { data } = await serverApi.importCreateSession({ import_type: 'archive', file_name: file.name, total_bytes: file.size })
      setArchiveSessionId(data.id)
      applyResponse(data)
      await uploadArchiveChunks(data.id, file, data.limits.chunk_size_bytes, 0)
      await refresh()
    } catch (e: any) {
      setError(e instanceof UploadSourceChangedError
        ? { code: 'IMPORT_SOURCE_CHANGED', i18nKey: 'api.import.source_changed', params: { path: file.name } }
        : toUploadError(e))
    } finally {
      setSendingArchive(false)
    }
  }

  useEffect(() => {
    if (!sendingArchive) return
    const handler = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [sendingArchive])

  // EN: The upload ends for this tab once the server takes over, even if the screen is closed later.
  // JA: サーバー側の処理に移ったら、このタブのアップロードは終わりとする。画面を後で閉じても影響しない。
  useEffect(() => {
    if (status !== 'completed' && status !== 'failed') return
    refreshNotificationsNow()
    window.dispatchEvent(new CustomEvent('task-started'))
    if (status !== 'completed') return
    onImported()
    const timer = setTimeout(() => { resetFolderUpload(); onClose() }, 2000)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status])

  const patchField = (patch: Record<string, any>) => {
    if (sessionId && !TERMINAL_IMPORT_STATES.includes(status)) patchSession(patch)
  }

  const commit = async () => {
    try {
      await flushPatch()
      await commitSession(isProxy || eulaKnown || eulaChecked)
      markFolderCommitted()
    } catch (e: any) {
      setError(toUploadError(e))
    }
  }

  /** EN: Stop counting. A session chosen to be continued is kept. JA: 数えるのをやめる。続きから送る予定だったセッションは残す。 */
  const stopChoosing = async () => {
    const resumed = folder.session
    resetFolderUpload()
    setUnfinished(resumed)
  }

  const discard = async () => {
    // EN: Stop sending first, so that no request reaches the cancelled session. Forget it only after it is cancelled,
    //     because the screen then looks for unfinished sessions.
    // JA: 取り消したセッションにリクエストが届かないよう、先に送信を止める。画面はその後に途中のセッションを
    //     探すため、取り消しが済んでから状態を消す。
    pauseFolderUpload()
    if (unfinished) await serverApi.importCancel(unfinished.id).catch(() => undefined)
    else await cancelSession().catch((e) => logger.warn('Import cancel failed', e))
    resetFolderUpload()
    startOver()
    setArchiveSessionId(null)
    setArchiveFile(null)
    setForm(DEFAULT_UPLOAD_FORM)
    setEulaChecked(false)
  }

  const warnings: any[] = useMemo(() => (Array.isArray(session?.config?.warnings) ? session!.config.warnings : []), [session])
  const sanitized: any[] = useMemo(() => (Array.isArray(session?.config?.sanitized) ? session!.config.sanitized : []), [session])

  return {
    kind, setKind, folder, unfinished, archiveFile, sendingArchive, sessionId, storage, form, setForm,
    versionsLoading, setVersionsLoading, eulaChecked, setEulaChecked, error, session, busy, patchError,
    isProxy, status, eulaKnown, warnings, sanitized, userTouchedServerType,
    selectFolder, selectArchive, patchField, commit, stopChoosing, discard,
  }
}

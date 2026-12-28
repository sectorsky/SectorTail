// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: State of the upload screens: the session being edited, its settings, and the upload that keeps running outside
 *     the screen.
 * JA: アップロード画面の状態。編集中のセッションとその設定、および画面の外で動き続けるアップロードを扱う。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'

import { serverApi } from '@/lib/api'
import { importUpload } from '@/lib/upload/importUpload'
import type { UploadSource } from '@/lib/upload/sourceFiles'
import { toUploadError, type UploadError } from '@/lib/upload/uploadJob'
import { logger } from '@/lib/logger'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { isProxyServerType } from '@/lib/serverTypes'
import { DEFAULT_UPLOAD_FORM, mergeUploadFormFromSessionData, type UploadImportFormState } from './importUploadHelpers'
import { useUpload } from '../upload/useUpload'
import { useImportSession } from './useImportSession'

export const TERMINAL_IMPORT_STATES = ['completed', 'failed', 'cancelled', 'expired']
const RECEIVING_STATES = ['created', 'uploading', 'interrupted']

export function useImportUpload({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const upload = useUpload(importUpload)
  const [kind, setKind] = useState<'archive' | 'folder'>(upload.phase === 'idle' ? 'archive' : upload.kind)
  /** EN: An import that has received everything and waits for the user. JA: すべて受信済みで、利用者の操作を待っている取り込み。 */
  const [receivedId, setReceivedId] = useState<string | null>(null)
  /** EN: An earlier upload that this tab is not sending. JA: このタブでは送信していない、以前のアップロード。 */
  const [unfinished, setUnfinished] = useState<any>(null)
  const [storage, setStorage] = useState<{ free_bytes: number; required_bytes: number; sufficient: boolean } | null>(null)
  const [form, setForm] = useState<UploadImportFormState>(DEFAULT_UPLOAD_FORM)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [error, setError] = useState<UploadError | null>(null)

  const sessionId: string | null = upload.session?.id ?? receivedId
  const { session, busy, patchError, clearPatchError, patchSession, flushPatch, commitSession, cancelSession } = useImportSession(sessionId)
  const status = session?.status || ''
  const isProxy = isProxyServerType(form.server_type)
  const eulaKnown = Boolean(session?.config?.eula_accepted)

  const applyResponse = useCallback((data: any) => {
    if (data.storage) setStorage(data.storage)
    setForm((current) => mergeUploadFormFromSessionData(current, data))
  }, [])

  useEffect(() => {
    if (upload.session) applyResponse(upload.session)
  }, [upload.session, applyResponse])

  // EN: "vanilla" is the type of a session nobody has set, so show the one found in the files instead.
  // JA: vanilla は、誰も種別を選んでいないセッションの値。その場合は、ファイルから判定された種別を表示する。
  const detectedType: string | undefined = session?.config?.server_type === 'vanilla' ? session.config.detected?.server_type : undefined
  useEffect(() => {
    if (detectedType) setForm((current) => ({ ...current, server_type: detectedType }))
  }, [detectedType])

  useEffect(() => {
    if (sessionId) return
    let active = true
    serverApi.importListSessions({ limit: 5 })
      .then((res) => {
        const found = (res.data.items || []).find((item: any) => (
          item.status === 'commit_pending' || RECEIVING_STATES.includes(item.status)
        ) && ['archive', 'folder'].includes(item.import_type))
        if (!active || !found || importUpload.getState().phase !== 'idle') return
        setKind(found.import_type)
        if (!found.upload_complete) setUnfinished(found)
        else {
          setReceivedId(found.id)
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
  }, [clearPatchError])

  const selectFolder = (source: UploadSource) => {
    const resume = unfinished
    startOver()
    void importUpload.chooseFolder(source, resume)
  }

  const selectArchive = (file: File) => {
    const resume = unfinished
    startOver()
    void importUpload.chooseArchive(file, resume)
  }

  // EN: The upload ends for this tab once the server takes over, even if the screen is closed later.
  // JA: サーバー側の処理に移ったら、このタブのアップロードは終わりとする。画面を後で閉じても影響しない。
  useEffect(() => {
    if (status !== 'completed' && status !== 'failed') return
    refreshNotificationsNow()
    window.dispatchEvent(new CustomEvent('task-started'))
    if (status !== 'completed') return
    onImported()
    const timer = setTimeout(() => { importUpload.reset(); onClose() }, 2000)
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
      importUpload.markCommitted()
    } catch (e: any) {
      setError(toUploadError(e))
    }
  }

  /** EN: Stop counting. A session chosen to be continued is kept. JA: 数えるのをやめる。続きから送る予定だったセッションは残す。 */
  const stopChoosing = () => {
    const resumed = upload.session
    importUpload.reset()
    setUnfinished(resumed)
  }

  const discard = async () => {
    // EN: Stop sending first, so that no request reaches the cancelled session. Forget it only after it is cancelled,
    //     because the screen then looks for unfinished sessions.
    // JA: 取り消したセッションにリクエストが届かないよう、先に送信を止める。画面はその後に途中のセッションを
    //     探すため、取り消しが済んでから状態を消す。
    importUpload.pause()
    if (unfinished) await serverApi.importCancel(unfinished.id).catch(() => undefined)
    else await cancelSession().catch((e) => logger.warn('Import cancel failed', e))
    importUpload.reset()
    startOver()
    setReceivedId(null)
    setForm(DEFAULT_UPLOAD_FORM)
    setEulaChecked(false)
  }

  const warnings: any[] = useMemo(() => (Array.isArray(session?.config?.warnings) ? session!.config.warnings : []), [session])
  const sanitized: any[] = useMemo(() => (Array.isArray(session?.config?.sanitized) ? session!.config.sanitized : []), [session])

  return {
    kind, setKind, upload, unfinished, sessionId, storage, form, setForm,
    eulaChecked, setEulaChecked, error, session, busy, patchError,
    isProxy, status, eulaKnown, warnings, sanitized,
    selectFolder, selectArchive, patchField, commit, stopChoosing, discard,
  }
}

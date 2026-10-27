'use client'
/**
 * [今回追加: インポート刷新 Part 06] インポートセッション状態フック (REQ-006/021/022)。
 *
 * セッションのライフサイクル (作成 → PATCH (デバウンス) → アップロード →
 * ポーリング → commit → 完了/失敗) を 1 箇所に集約する。UI (ImportModal) は
 * 本フックの状態を読み、表示のみを担当する (表示文字列はモーダル側で i18n 化)。
 *
 * 重要な挙動:
 *   - PATCH は 500ms デバウンス (連続編集で API を叩きすぎない)〔補完 C-10〕。
 *   - ポーリングはモーダルを閉じてもバックグラウンド継続する (REQ-021)。
 *     フックはアンマウントでタイマーを止めるが、サーバー側セッションは残るため
 *     再オープン時に GET で再追跡できる。
 *   - 選び直し (別ファイル/フォルダ選択) 時は旧セッションを DELETE してから
 *     新規作成する (旧受信データを流用しない)。
 *   - 名前競合などの 409 は即時エラー表示し、自動改名は行わない (REQ-013)。
 */
import { useCallback, useEffect, useRef, useState } from 'react'

import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'

/** セッション詳細 (GET /sessions/{id} 応答)。 */
export interface ImportSessionState {
  id: string
  import_type: string
  status: string
  target_server_name: string
  display_name: string
  assigned_port: number | null
  port_secondary: number | null
  config: Record<string, any>
  total_bytes: number
  received_bytes: number
  total_files: number
  received_files: number
  next_chunk_index: number
  commit_requested: boolean
  progress: {
    overall_percent?: number
    phase?: string
    phase_percent?: number
    bytes_per_sec?: number | null
    eta_seconds?: number | null
  }
  error: { code: string; i18n_key: string; params: Record<string, any> } | null
  task_id: string | null
  server_id: string | null
  resume: Record<string, any>
  warnings_count: number
}

export interface UseImportSessionResult {
  session: ImportSessionState | null
  busy: boolean
  /** PATCH の送信に失敗したときのエラー (409 名前競合等を即時表示する) */
  patchError: { code: string; i18nKey: string; params: Record<string, any> } | null
  clearPatchError: () => void
  refresh: () => Promise<ImportSessionState | null>
  patchSession: (patch: Record<string, any>) => void
  flushPatch: () => Promise<void>
  commitSession: (eulaAccepted: boolean) => Promise<{ task_id: string | null } | null>
  cancelSession: () => Promise<void>
}

const POLL_ACTIVE_MS = 1500
const POLL_IDLE_MS = 5000

export function useImportSession(sessionId: string | null): UseImportSessionResult {
  const [session, setSession] = useState<ImportSessionState | null>(null)
  const [busy, setBusy] = useState(false)
  const [patchError, setPatchError] = useState<UseImportSessionResult['patchError']>(null)
  const pollTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const patchTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pendingPatch = useRef<Record<string, any>>({})

  const clearPatchError = useCallback(() => setPatchError(null), [])

  const refresh = useCallback(async (): Promise<ImportSessionState | null> => {
    if (!sessionId) {
      setSession(null)
      setPatchError(null)
      pendingPatch.current = {}
      return null
    }
    const res = await serverApi.importGetSession(sessionId)
    const data = res.data as ImportSessionState
    setSession(data)
    return data
  }, [sessionId])

  // ポーリング (進捗・速度・ETA・warnings_count・resume の追跡)。
  // status が終端 (completed/failed/cancelled/expired) なら停止する。
  useEffect(() => {
    if (!sessionId) return
    let cancelled = false
    const tick = async () => {
      if (cancelled) return
      try {
        const data = await refresh()
        const status = data?.status || ''
        const terminal = ['completed', 'failed', 'cancelled', 'expired'].includes(status)
        const active = ['uploading', 'extracting', 'processing', 'registering', 'commit_pending'].includes(status)
        pollTimer.current = setTimeout(
          tick,
          terminal ? POLL_IDLE_MS : active ? POLL_ACTIVE_MS : POLL_IDLE_MS,
        )
      } catch {
        // 通信断は次回ポーリングに委ねる (無限リトライ防止のため失敗しても間隔は伸ばす)。
        pollTimer.current = setTimeout(tick, POLL_IDLE_MS)
      }
    }
    tick()
    return () => {
      cancelled = true
      if (pollTimer.current) clearTimeout(pollTimer.current)
    }
  }, [sessionId, refresh])

  // PATCH は 500ms デバウンス (連続編集を 1 回に束ねる)〔補完 C-10〕。
  const sendPatch = useCallback(async () => {
    if (!sessionId || Object.keys(pendingPatch.current).length === 0) return
    const payload = pendingPatch.current
    pendingPatch.current = {}
    try {
      const res = await serverApi.importPatchSession(sessionId, payload)
      setSession(res.data as ImportSessionState)
      setPatchError(null)
    } catch (e: any) {
      const detail = e?.response?.data?.detail
      if (detail && typeof detail === 'object' && detail.code) {
        setPatchError({ code: detail.code, i18nKey: detail.i18n_key, params: detail.params || {} })
      } else {
        logger.error('Import patch error', e)
        setPatchError({ code: 'IMPORT_INTERNAL', i18nKey: 'api.import.internal_error', params: {} })
      }
    }
  }, [sessionId])

  const patchSession = useCallback(
    (patch: Record<string, any>) => {
      pendingPatch.current = { ...pendingPatch.current, ...patch }
      if (patchTimer.current) clearTimeout(patchTimer.current)
      patchTimer.current = setTimeout(() => { void sendPatch() }, 500)
    },
    [sendPatch],
  )

  const flushPatch = useCallback(async () => {
    if (patchTimer.current) {
      clearTimeout(patchTimer.current)
      patchTimer.current = null
    }
    await sendPatch()
  }, [sendPatch])

  useEffect(() => () => {
    if (patchTimer.current) clearTimeout(patchTimer.current)
  }, [])

  const commitSession = useCallback(
    async (eulaAccepted: boolean): Promise<{ task_id: string | null } | null> => {
      if (!sessionId) return null
      await flushPatch()
      setBusy(true)
      try {
        const res = await serverApi.importCommit(sessionId, { eula_accepted: eulaAccepted })
        await refresh()
        return res.data as { task_id: string | null }
      } finally {
        setBusy(false)
      }
    },
    [sessionId, flushPatch, refresh],
  )

  const cancelSession = useCallback(async () => {
    if (!sessionId) return
    setBusy(true)
    try {
      await serverApi.importCancel(sessionId)
      await refresh()
    } finally {
      setBusy(false)
    }
  }, [sessionId, refresh])

  return {
    session,
    busy,
    patchError,
    clearPatchError,
    refresh,
    patchSession,
    flushPatch,
    commitSession,
    cancelSession,
  }
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The folder upload of this tab. It lives outside React, so moving to another screen or a short outage does not
 *     interrupt it, and any screen can show its progress.
 * JA: このタブで実行中のフォルダのアップロード。React の外に置くことで、画面の移動や短い通信断では中断せず、
 *     どの画面からも進み具合を表示できる。
 */
import { serverApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import type { OutgoingFile } from './batchQueue'
import { BatchSender, toTotals, type StopReason, type TransferTotals } from './batchSender'
import { openFile, scanFolder, type FolderScan, type FolderSource, type ScannedFile } from './folderScan'

/**
 * EN: scanning → (confirm) → preparing → sending ⇄ paused → (unsent) → sent. "failed" needs a new choice of folder.
 * JA: scanning → (confirm) → preparing → sending ⇄ paused → (unsent) → sent の順に進む。failed はフォルダの選び直しが必要。
 */
export type UploadPhase = 'idle' | 'scanning' | 'confirm' | 'preparing' | 'sending' | 'paused' | 'unsent' | 'sent' | 'failed'

export interface UploadError {
  code: string
  i18nKey: string
  params: Record<string, any>
}

export interface UnsentFile {
  id: number
  path: string
}

export interface FolderUploadState {
  phase: UploadPhase
  /** EN: Response of the created session, or of the session being resumed. JA: 作成した、または再開するセッションの応答。 */
  session: any
  folderName: string
  files: number
  bytes: number
  receivedFiles: number
  receivedBytes: number
  bytesPerSecond: number | null
  waiting: boolean
  pausedBy: StopReason | 'paused' | null
  unsent: UnsentFile[]
  error: UploadError | null
  /** EN: The dialog shows the progress itself. JA: ダイアログ自体が進み具合を表示している。 */
  dialogOpen: boolean
}

const IDLE: FolderUploadState = {
  phase: 'idle', session: null, folderName: '', files: 0, bytes: 0, receivedFiles: 0, receivedBytes: 0,
  bytesPerSecond: null, waiting: false, pausedBy: null, unsent: [], error: null, dialogOpen: false,
}

/** EN: Above either limit, the user confirms before sending and sees faster ways. JA: どちらかを超えたら、送る前に確認し、より速い方法も示す。 */
export const LARGE_FOLDER_BYTES = 5 * 1024 ** 3
export const LARGE_FOLDER_FILES = 20_000

const PAGE_SIZE = 2000
const SKIP_PAGE_SIZE = 10_000
const SPEED_WINDOW_MS = 20_000
const BUSY_PHASES: UploadPhase[] = ['scanning', 'preparing', 'sending', 'paused', 'unsent']

export const isLargeFolder = (files: number, bytes: number) => bytes > LARGE_FOLDER_BYTES || files > LARGE_FOLDER_FILES

export function toUploadError(error: any): UploadError {
  const detail = error?.response?.data?.detail
  if (detail && typeof detail === 'object' && detail.code) {
    return { code: detail.code, i18nKey: detail.i18n_key, params: detail.params || {} }
  }
  logger.error('Import upload error', error)
  return { code: 'IMPORT_INTERNAL', i18nKey: 'api.import.internal_error', params: {} }
}

let state = IDLE
let scan: FolderScan | null = null
let sender: BatchSender | null = null
let unsentItems = new Map<number, ScannedFile>()
let scanAbort = new AbortController()
let samples: { at: number; bytes: number }[] = []
let committed = false
let wakeLock: { release: () => Promise<void> } | null = null
const listeners = new Set<() => void>()

export const getFolderUpload = (): FolderUploadState => state
export const getIdleFolderUpload = (): FolderUploadState => IDLE

export function subscribeFolderUpload(listener: () => void): () => void {
  listeners.add(listener)
  return () => { listeners.delete(listener) }
}

const warnBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault()

function update(patch: Partial<FolderUploadState>): void {
  const wasBusy = BUSY_PHASES.includes(state.phase)
  state = { ...state, ...patch }
  const busy = BUSY_PHASES.includes(state.phase)
  if (busy && !wasBusy) window.addEventListener('beforeunload', warnBeforeLeaving)
  if (!busy && wasBusy) window.removeEventListener('beforeunload', warnBeforeLeaving)
  listeners.forEach((listener) => listener())
}

/**
 * EN: Keep the device awake while sending, where the browser allows it. Phones stop the upload when the screen turns off.
 * JA: ブラウザが許す場合、送信中は端末をスリープさせない。スマホでは画面が消えるとアップロードが止まる。
 */
async function keepAwake(active: boolean): Promise<void> {
  try {
    if (active) wakeLock ??= await (navigator as any).wakeLock?.request('screen')
    else {
      await wakeLock?.release()
      wakeLock = null
    }
  } catch {
    wakeLock = null
  }
}

function measureSpeed(bytes: number): number | null {
  const now = Date.now()
  samples.push({ at: now, bytes })
  samples = samples.filter((sample) => now - sample.at <= SPEED_WINDOW_MS)
  const elapsed = now - samples[0].at
  return elapsed < 1000 ? null : ((bytes - samples[0].bytes) / elapsed) * 1000
}

function showTotals(totals: TransferTotals): void {
  update({
    files: totals.totalFiles, bytes: totals.totalBytes, receivedFiles: totals.receivedFiles, receivedBytes: totals.receivedBytes,
    bytesPerSecond: measureSpeed(totals.receivedBytes),
  })
}

/** EN: Count the chosen folder, then start or ask first. Pass a session to continue it. JA: 選ばれたフォルダを数え、開始するか先に確認する。続きから送る場合はセッションを渡す。 */
export async function chooseFolder(source: FolderSource, resume: any = null): Promise<void> {
  scanAbort.abort()
  const abort = new AbortController()
  scanAbort = abort
  sender = null
  unsentItems = new Map()
  committed = false
  state = { ...IDLE, dialogOpen: state.dialogOpen }
  update({ phase: 'scanning', session: resume })
  try {
    const result = await scanFolder(source, (files, bytes) => update({ files, bytes }), abort.signal)
    if (result.files.length === 0) {
      return update({ phase: 'failed', error: { code: 'IMPORT_VALIDATION', i18nKey: 'import.folder_empty_error', params: {} } })
    }
    scan = result
    update({ folderName: result.name, files: result.files.length, bytes: result.bytes })
    if (!resume) {
      const created = await serverApi.importCreateSession({
        import_type: 'folder', folder_name: result.name.slice(0, 128), total_files: result.files.length, total_bytes: result.bytes,
      })
      if (abort.signal.aborted) return void serverApi.importCancel(created.data.id).catch(() => undefined)
      update({ session: created.data })
      if (isLargeFolder(result.files.length, result.bytes)) return update({ phase: 'confirm' })
    }
    await startFolderUpload()
  } catch (error) {
    if (!abort.signal.aborted) update({ phase: 'failed', error: toUploadError(error) })
  }
}

/** EN: Register the file list, which also tells what was already received, and send the rest. JA: ファイル一覧を登録し、受信済みの範囲を確かめてから、残りを送る。 */
export async function startFolderUpload(): Promise<void> {
  if (!scan || !state.session) return
  const current = scan
  const sessionId: string = state.session.id
  update({ phase: 'preparing', error: null, pausedBy: null, unsent: [], receivedFiles: 0, receivedBytes: 0 })
  try {
    const scanId = `${Date.now()}-${Math.random().toString(36).slice(2)}`
    const outgoing: OutgoingFile[] = []
    unsentItems = new Map()
    let limits = { chunk_size_bytes: 0, folder_parallel: 0 }
    let totals: TransferTotals | null = null
    for (let start = 0; start < Math.max(current.files.length, current.emptyDirs.length); start += PAGE_SIZE) {
      const page = current.files.slice(start, start + PAGE_SIZE)
      const res = await serverApi.importRegisterFiles(sessionId, {
        scan: scanId,
        files: page.map(({ path, file }) => [path, file?.size ?? 0, file ? Math.floor(file.lastModified / 1000) : 0]),
        empty_dirs: current.emptyDirs.slice(start, start + PAGE_SIZE),
        final: start + PAGE_SIZE >= Math.max(current.files.length, current.emptyDirs.length),
      })
      if (scan !== current) return
      ;(res.data.files as [number, number][]).forEach(([id, received], index) => {
        const { path, file } = page[index]
        if (!file) unsentItems.set(id, page[index])
        else if (file.size === 0 || received < file.size) outgoing.push({ id, path, file, received })
      })
      totals = toTotals(res.data)
      limits = res.data.limits
      update({ receivedFiles: Math.min(start + PAGE_SIZE, current.files.length) })
    }
    samples = []
    if (totals) showTotals(totals)
    if (totals?.complete) return finish()
    sender = new BatchSender(sessionId, outgoing, { batchBytes: limits.chunk_size_bytes, parallel: limits.folder_parallel }, {
      onProgress: showTotals,
      onWaiting: (waiting) => update({ waiting }),
      onUnsent: (item) => unsentItems.set(item.id, scanned(current, item)),
    })
    await send(sender)
  } catch (error) {
    if (scan === current) update({ phase: 'failed', error: toUploadError(error) })
  }
}

let byPath: { scan: FolderScan; index: Map<string, ScannedFile> } | null = null
function scanned(current: FolderScan, item: OutgoingFile): ScannedFile {
  if (byPath?.scan !== current) byPath = { scan: current, index: new Map(current.files.map((file) => [file.path, file])) }
  return byPath.index.get(item.path)!
}

async function send(current: BatchSender): Promise<void> {
  update({ phase: 'sending', pausedBy: null, waiting: false })
  void keepAwake(true)
  const stopped = await current.run()
  void keepAwake(false)
  if (sender !== current) return
  update({ waiting: false, bytesPerSecond: null })
  samples = []
  if (stopped === 'ended') update({ phase: 'failed', error: { code: 'IMPORT_INVALID_STATE', i18nKey: 'import.upload_ended', params: {} } })
  else if (stopped) update({ phase: 'paused', pausedBy: stopped })
  else if (unsentItems.size > 0) update({ phase: 'unsent', unsent: Array.from(unsentItems, ([id, file]) => ({ id, path: file.path })) })
  else finish()
}

function finish(): void {
  scan = null
  sender = null
  byPath = null
  update({ phase: 'sent', receivedFiles: state.files, receivedBytes: state.bytes })
  leaveToServer()
}

/** EN: Nothing is left to do in this tab once everything was sent and the import was confirmed. JA: すべて送り終えて取り込みも確定していれば、このタブですることは残っていない。 */
function leaveToServer(): void {
  if (state.phase === 'sent' && committed && !state.dialogOpen) resetFolderUpload()
}

export function markFolderCommitted(): void {
  committed = true
}

export const pauseFolderUpload = () => sender?.pause()
export const retryConnectionNow = () => sender?.retryNow()

export async function resumeFolderUpload(): Promise<void> {
  // EN: After a change of the listed files, the list has to be registered again first.
  // JA: 一覧のファイルが変わった場合は、先に一覧を登録し直す必要がある。
  if (state.pausedBy === 'changed' || !sender) return startFolderUpload()
  await send(sender)
}

/** EN: Open the files that failed once more and send them. JA: 失敗したファイルを開き直し、もう一度送る。 */
export async function retryUnsentFiles(): Promise<void> {
  update({ phase: 'preparing' })
  for (const item of unsentItems.values()) {
    if (item.origin) item.file = await openFile(item.origin).catch(() => undefined)
  }
  await startFolderUpload()
}

/** EN: Leave out the files that could not be sent. Only call this after the user has chosen it. JA: 送れなかったファイルを除外する。利用者が選んだ後にだけ呼び出す。 */
export async function skipUnsentFiles(): Promise<void> {
  const ids = Array.from(unsentItems.keys())
  try {
    let totals: TransferTotals | null = null
    for (let start = 0; start < ids.length; start += SKIP_PAGE_SIZE) {
      totals = toTotals((await serverApi.importSkipFiles(state.session.id, ids.slice(start, start + SKIP_PAGE_SIZE))).data)
    }
    unsentItems = new Map()
    if (totals) showTotals(totals)
    if (totals?.complete) finish()
    else await startFolderUpload()
  } catch (error) {
    update({ error: toUploadError(error) })
  }
}

/** EN: Forget the upload in this tab. Cancelling the session itself is a separate request. JA: このタブのアップロードを忘れる。セッション自体の取り消しは別のリクエストで行う。 */
export function resetFolderUpload(): void {
  scanAbort.abort()
  const previous = sender
  sender = null
  scan = null
  byPath = null
  unsentItems = new Map()
  previous?.pause()
  update({ ...IDLE, dialogOpen: state.dialogOpen })
}

export function setImportDialogOpen(dialogOpen: boolean): void {
  update({ dialogOpen })
  leaveToServer()
}

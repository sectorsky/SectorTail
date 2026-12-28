// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One upload of this tab, from counting the files to the last byte. It lives outside React, so moving to another
 *     screen or a short outage does not interrupt it, and any screen can show its progress.
 * JA: このタブの 1 件のアップロード。ファイルの集計から最後まで送り終えるまでを受け持つ。React の外に置くことで、
 *     画面の移動や短い通信断では中断せず、どの画面からも進み具合を表示できる。
 */
import { buildCsrfHeaders, getApiBase } from '@/lib/api'
import { logger } from '@/lib/logger'
import { BatchSender, buildBatchBody, toTotals, type StopReason, type TransferTotals } from './batchSender'
import { countFiles, type SourceFiles, type UploadSource } from './sourceFiles'

/**
 * EN: scanning → (confirm) → preparing → (question) → sending ⇄ paused → (unsent) → sent. "different" waits because the
 *     chosen file is not the one sent before, and "failed" needs a new choice of files. Uploads of the file manager end
 *     with placing ⇄ held, where the server puts the files in place or needs an answer first.
 * JA: scanning → (confirm) → preparing → (question) → sending ⇄ paused → (unsent) → sent の順に進む。different は、
 *     選ばれたファイルが前回と違うため止まっている状態。failed はファイルの選び直しが必要。ファイルマネージャーの
 *     アップロードは、最後に placing ⇄ held となり、サーバーがファイルを配置するか、先に答えを必要としている。
 */
export type UploadPhase =
  | 'idle' | 'scanning' | 'confirm' | 'preparing' | 'question' | 'different' | 'sending' | 'paused' | 'unsent' | 'placing' | 'held' | 'sent' | 'failed'

export interface UploadError {
  code: string
  i18nKey: string
  params: Record<string, any>
}

export interface UploadState {
  phase: UploadPhase
  /** EN: Response of the created session, or of the session being resumed. JA: 作成した、または再開するセッションの応答。 */
  session: any
  /** EN: Name of the chosen folder or file. JA: 選ばれたフォルダまたはファイルの名前。 */
  sourceName: string
  files: number
  bytes: number
  receivedFiles: number
  receivedBytes: number
  bytesPerSecond: number | null
  waiting: boolean
  pausedBy: StopReason | 'paused' | null
  /** EN: Paths of the files that could not be sent. JA: 送れなかったファイルのパス。 */
  unsent: string[]
  error: UploadError | null
}

export const IDLE_UPLOAD: UploadState = {
  phase: 'idle', session: null, sourceName: '', files: 0, bytes: 0, receivedFiles: 0, receivedBytes: 0,
  bytesPerSecond: null, waiting: false, pausedBy: null, unsent: [], error: null,
}

export interface UploadPage {
  scan: string
  files: [string, number, number][]
  empty_dirs: string[]
  final: boolean
}

/** EN: What an upload asks from the server. JA: アップロードがサーバーに求めること。 */
export interface UploadApi {
  create: (files: SourceFiles) => Promise<{ data: any }>
  register: (id: string, page: UploadPage) => Promise<{ data: any }>
  skip: (id: string, fileIds: number[]) => Promise<{ data: any }>
  cancel: (id: string) => Promise<unknown>
  /** EN: Address of the session below the API base. JA: API の基点から見た、セッションのアドレス。 */
  url: (id: string) => string
  /** EN: Error shown when nothing was chosen, and when the session is gone. JA: 何も選ばれなかったとき、セッションが終わっていたときに表示するエラー。 */
  emptyKey: string
  endedKey: string
  acceptsEmptyFolders?: boolean
}

/** EN: Above either limit, the user confirms before sending and sees faster ways. JA: どちらかを超えたら、送る前に確認し、より速い方法も示す。 */
export const LARGE_UPLOAD_BYTES = 5 * 1024 ** 3
export const LARGE_UPLOAD_FILES = 20_000
export const isLargeUpload = (files: number, bytes: number) => bytes > LARGE_UPLOAD_BYTES || files > LARGE_UPLOAD_FILES

const PAGE_SIZE = 2000
const SKIP_PAGE_SIZE = 10_000
const SPEED_WINDOW_MS = 20_000
const SAMPLE_BYTES = 16 * 1024
const MAX_COMPARED_FILES = 150
const RECOVERY_EVENTS = ['online', 'sectortail:server-recovered']
const BUSY_PHASES: UploadPhase[] = ['scanning', 'preparing', 'question', 'sending', 'paused', 'unsent']

export function toUploadError(error: any): UploadError {
  const detail = error?.response?.data?.detail
  if (detail && typeof detail === 'object' && detail.code) {
    return { code: detail.code, i18nKey: detail.i18n_key, params: detail.params || {} }
  }
  logger.error('Upload error', error)
  return { code: 'IMPORT_INTERNAL', i18nKey: 'api.import.internal_error', params: {} }
}

let wakeLock: { release: () => Promise<void> } | null = null
let awakeFor = 0

/**
 * EN: Keep the device awake while sending, where the browser allows it. Phones stop the upload when the screen turns off.
 * JA: ブラウザが許す場合、送信中は端末をスリープさせない。スマホでは画面が消えるとアップロードが止まる。
 */
async function keepAwake(active: boolean): Promise<void> {
  awakeFor += active ? 1 : -1
  try {
    if (active) wakeLock ??= await (navigator as any).wakeLock?.request('screen')
    if (awakeFor > 0) return
    await wakeLock?.release()
    wakeLock = null
  } catch {
    wakeLock = null
  }
}

export class UploadJob<S extends UploadState = UploadState> {
  protected state: S
  protected source: SourceFiles | null = null
  private sender: BatchSender | null = null
  private ids: number[] = []
  private unsent = new Set<number>()
  private counting = new AbortController()
  private samples: { at: number; bytes: number }[] = []
  private listeners = new Set<() => void>()
  /** EN: What to send, and the size of one request, as answered when the list was registered. JA: 一覧の登録時に決まった、送る内容と 1 回の量。 */
  private plan: { remaining: number[]; received: Map<number, number>; limits: { batchBytes: number; parallel: number } } | null = null

  constructor(protected api: UploadApi, protected readonly idle: S) {
    this.state = idle
  }

  getState = (): S => this.state
  getIdleState = (): S => this.idle

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => { this.listeners.delete(listener) }
  }

  protected update(patch: Partial<S>): void {
    const wasBusy = this.isBusy()
    this.state = { ...this.state, ...patch }
    if (this.isBusy() && !wasBusy) window.addEventListener('beforeunload', this.warnBeforeLeaving)
    if (!this.isBusy() && wasBusy) window.removeEventListener('beforeunload', this.warnBeforeLeaving)
    this.listeners.forEach((listener) => listener())
  }

  // EN: One function per upload, so that finishing one does not silence the warning for another.
  // JA: アップロードごとに別の関数にし、1 件が終わっても、ほかの 1 件の警告が消えないようにする。
  private warnBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault()

  protected isBusy(): boolean {
    return BUSY_PHASES.includes(this.state.phase)
  }

  /** EN: State that survives a new choice of files. JA: ファイルを選び直しても残す状態。 */
  protected keptState(): Partial<S> {
    return {}
  }

  /** EN: Whether to ask before sending this much. JA: この量を送る前に確認するかどうか。 */
  protected needsConfirmation(files: SourceFiles): boolean {
    return isLargeUpload(files.count, files.bytes)
  }

  /** EN: Count the chosen files, then start or ask first. Pass a session to continue it. JA: 選ばれたファイルを数え、開始するか先に確認する。続きから送る場合はセッションを渡す。 */
  async choose(chosen: UploadSource, resume: any = null): Promise<void> {
    this.counting.abort()
    const abort = new AbortController()
    this.counting = abort
    this.sender = null
    this.unsent = new Set()
    this.update({ ...this.idle, ...this.keptState(), phase: 'scanning', session: resume })
    try {
      const files = await countFiles(chosen, (count, bytes) => this.update({ files: count, bytes } as Partial<S>), abort.signal)
      if (files.count === 0 && !(this.api.acceptsEmptyFolders && files.emptyDirs.length > 0)) return this.fail({ code: 'IMPORT_VALIDATION', i18nKey: this.api.emptyKey, params: {} })
      this.source = files
      this.update({ sourceName: files.name || (files.count > 0 ? files.path(0) : files.emptyDirs[0]), files: files.count, bytes: files.bytes } as Partial<S>)
      if (!resume) {
        const created = await this.api.create(files)
        // EN: The user gave up while the session was being created. JA: セッションの作成中に、利用者がやめた場合。
        if (abort.signal.aborted) return void this.api.cancel(created.data.id).catch(() => undefined)
        this.update({ session: created.data } as Partial<S>)
        if (this.needsConfirmation(files)) return this.update({ phase: 'confirm' } as Partial<S>)
      }
      await this.start()
    } catch (error) {
      if (!abort.signal.aborted) this.failWith(error)
    }
  }

  protected fail(error: UploadError): void {
    this.update({ phase: 'failed', error } as Partial<S>)
  }

  protected failWith(error: unknown): void {
    this.fail(toUploadError(error))
  }

  /** EN: Register the file list, which also tells what was already received, and send the rest. JA: ファイル一覧を登録し、受信済みの範囲を確かめてから、残りを送る。 */
  async start(): Promise<void> {
    const files = this.source
    if (!files || !this.state.session) return
    const sessionId: string = this.state.session.id
    this.update({ phase: 'preparing', error: null, pausedBy: null, unsent: [], receivedFiles: 0, receivedBytes: 0 } as unknown as Partial<S>)
    try {
      const answer = await this.register(files, sessionId)
      if (!answer || this.source !== files) return
      const totals = toTotals(answer)
      this.samples = []
      this.showTotals(totals)
      if (await this.isDifferent(files, sessionId)) return this.update({ phase: 'different' } as Partial<S>)
      if (this.source !== files || this.takesOver(answer)) return
      if (totals.complete) return this.finish()
      await this.send()
    } catch (error) {
      if (this.source === files) this.failWith(error)
    }
  }

  private async register(files: SourceFiles, sessionId: string): Promise<any> {
    const scan = `${Date.now()}-${Math.random().toString(36).slice(2)}`
    const pages = Math.max(files.count, files.emptyDirs.length)
    const remaining: number[] = []
    const received = new Map<number, number>()
    this.ids = []
    this.unsent = new Set()
    let answer: any = null
    for (let start = 0; start < pages; start += PAGE_SIZE) {
      const end = Math.min(start + PAGE_SIZE, files.count)
      const page: [string, number, number][] = []
      for (let index = start; index < end; index += 1) page.push([files.path(index), files.size(index), files.mtime(index)])
      answer = (await this.api.register(sessionId, {
        scan, files: page, empty_dirs: files.emptyDirs.slice(start, start + PAGE_SIZE), final: start + PAGE_SIZE >= pages,
      })).data
      if (this.source !== files) return null
      ;(answer.files as [number, number][]).forEach(([id, done], position) => {
        const index = start + position
        const size = files.size(index)
        this.ids[index] = id
        if (!files.readable(index)) this.unsent.add(index)
        else if (size === 0 || done < size) {
          remaining.push(index)
          if (done > 0) received.set(index, done)
        }
      })
      this.update({ receivedFiles: end } as Partial<S>)
    }
    const { chunk_size_bytes: batchBytes, folder_parallel: parallel } = answer.limits
    this.plan = { remaining, received, limits: { batchBytes, parallel } }
    return answer
  }

  /**
   * EN: Compare samples of the files sent in part, because a file with the same name, size, and date can still differ.
   *     A changed file among many starts over; a changed single file is left to the user.
   * JA: 途中まで送ったファイルの一部を比べる。名前・サイズ・日時が同じでも、中身が違うことがあるため。多数の中の
   *     1 つなら最初から送り直し、単独のファイルなら利用者に任せる。
   */
  private async isDifferent(files: SourceFiles, sessionId: string): Promise<boolean> {
    const { received, limits } = this.plan!
    if (received.size === 0) return false
    const compared = Array.from(received).slice(0, Math.max(1, Math.min(MAX_COMPARED_FILES, Math.floor(limits.batchBytes / (3 * SAMPLE_BYTES)))))
    const parts: { id: number; offset: number; length: number; file: File }[] = []
    for (const [index, done] of compared) {
      const file = await files.open(index)
      if (!file) continue
      const length = Math.min(SAMPLE_BYTES, done)
      const offsets = new Set([0, Math.floor((done - length) / 2), done - length])
      offsets.forEach((offset) => parts.push({ id: this.ids[index], offset, length, file }))
    }
    if (parts.length === 0) return false
    const discard = files.count > 1
    const response = await fetch(`${getApiBase()}${this.api.url(sessionId)}/compare?discard=${discard}`, {
      method: 'PUT',
      credentials: 'include',
      headers: buildCsrfHeaders('PUT', { 'Content-Type': 'application/octet-stream' }),
      body: buildBatchBody(parts),
    })
    const data = await response.json().catch(() => null)
    if (!response.ok) throw { response: { data } }
    const differing = new Set<number>(data.differing)
    if (differing.size === 0) return false
    if (!discard) return true
    for (const [index] of compared) if (differing.has(this.ids[index])) received.delete(index)
    this.showTotals(toTotals(data))
    return false
  }

  /**
   * EN: Lets an upload react to the answer for the finished list, for example to ask the user first. Returns whether it
   *     goes on by itself; otherwise sending starts.
   * JA: 一覧の登録が終わったときの応答に対応する。先に利用者に尋ねる場合などに使う。自分で続きを行う場合は true を
   *     返し、そうでなければ送信が始まる。
   */
  protected takesOver(answer: any): boolean {
    return answer === null
  }

  /** EN: Files the server does not need. JA: サーバーが必要としないファイルを外す。 */
  protected leaveOut(fileIds: number[]): void {
    if (!this.plan || fileIds.length === 0) return
    const unneeded = new Set(fileIds)
    this.plan.remaining = this.plan.remaining.filter((index) => !unneeded.has(this.ids[index]))
    this.unsent.forEach((index) => { if (unneeded.has(this.ids[index])) this.unsent.delete(index) })
  }

  protected async send(): Promise<void> {
    if (!this.source || !this.plan) return
    const { remaining, received, limits } = this.plan
    this.sender = new BatchSender(
      { url: `${this.api.url(this.state.session.id)}/batch`, files: this.source, ids: this.ids, remaining, received },
      { ...limits },
      {
        onProgress: (totals) => this.showTotals(totals),
        onWaiting: (waiting) => this.update({ waiting } as Partial<S>),
        onUnsent: (index) => this.unsent.add(index),
      },
    )
    this.plan = null
    await this.run(this.sender)
  }

  private async run(sender: BatchSender): Promise<void> {
    this.update({ phase: 'sending', pausedBy: null, waiting: false } as Partial<S>)
    void keepAwake(true)
    // EN: Waits between attempts grow up to half a minute. Do not sit them out once the server answers again.
    // JA: 再試行の間隔は最大 30 秒まで延びる。サーバーが再び応答したら、残りを待たずに再開する。
    RECOVERY_EVENTS.forEach((name) => window.addEventListener(name, this.retryConnectionNow))
    const stopped = await sender.run()
    RECOVERY_EVENTS.forEach((name) => window.removeEventListener(name, this.retryConnectionNow))
    void keepAwake(false)
    if (this.sender !== sender) return
    this.update({ waiting: false, bytesPerSecond: null } as Partial<S>)
    this.samples = []
    if (stopped === 'ended') this.fail({ code: 'IMPORT_INVALID_STATE', i18nKey: this.api.endedKey, params: {} })
    else if (stopped) this.update({ phase: 'paused', pausedBy: stopped } as Partial<S>)
    else if (this.unsent.size > 0) this.update({ phase: 'unsent', unsent: Array.from(this.unsent, this.source!.path) } as Partial<S>)
    else this.finish()
  }

  protected showTotals(totals: TransferTotals): void {
    this.update({
      files: totals.totalFiles, bytes: totals.totalBytes, receivedFiles: totals.receivedFiles, receivedBytes: totals.receivedBytes,
      bytesPerSecond: this.measureSpeed(totals.receivedBytes),
    } as Partial<S>)
  }

  private measureSpeed(bytes: number): number | null {
    const now = Date.now()
    this.samples.push({ at: now, bytes })
    this.samples = this.samples.filter((sample) => now - sample.at <= SPEED_WINDOW_MS)
    const elapsed = now - this.samples[0].at
    return elapsed < 1000 ? null : ((bytes - this.samples[0].bytes) / elapsed) * 1000
  }

  protected finish(): void {
    this.endSending('sent')
  }

  protected endSending(phase: UploadPhase): void {
    this.forgetFiles()
    this.update({ phase, receivedFiles: this.state.files, receivedBytes: this.state.bytes } as Partial<S>)
  }

  private forgetFiles(): void {
    this.source = null
    this.sender = null
    this.plan = null
    this.ids = []
    this.unsent = new Set()
  }

  pause = (): void => this.sender?.pause()
  retryConnectionNow = (): void => this.sender?.retryNow()

  resume = async (): Promise<void> => {
    // EN: After a change of the listed files, the list has to be registered again first.
    // JA: 一覧のファイルが変わった場合は、先に一覧を登録し直す必要がある。
    if (this.state.pausedBy === 'changed' || !this.sender) return this.start()
    await this.run(this.sender)
  }

  /** EN: Count the files that failed once more and send them. JA: 失敗したファイルを数え直し、もう一度送る。 */
  retryUnsent = async (): Promise<void> => {
    this.update({ phase: 'preparing' } as Partial<S>)
    for (const index of this.unsent) await this.source?.recount(index)
    await this.start()
  }

  /** EN: Leave out the files that could not be sent. Only call this after the user has chosen it. JA: 送れなかったファイルを除外する。利用者が選んだ後にだけ呼び出す。 */
  skipUnsent = async (): Promise<void> => {
    const ids = Array.from(this.unsent, (index) => this.ids[index])
    try {
      let totals: TransferTotals | null = null
      for (let start = 0; start < ids.length; start += SKIP_PAGE_SIZE) {
        totals = toTotals((await this.api.skip(this.state.session.id, ids.slice(start, start + SKIP_PAGE_SIZE))).data)
      }
      if (totals) this.showTotals(totals)
      if (totals?.complete) this.finish()
      else await this.start()
    } catch (error) {
      this.update({ error: toUploadError(error) } as Partial<S>)
    }
  }

  /** EN: Forget the upload in this tab. Cancelling the session itself is a separate request. JA: このタブのアップロードを忘れる。セッション自体の取り消しは別のリクエストで行う。 */
  reset(): void {
    this.counting.abort()
    const previous = this.sender
    this.forgetFiles()
    previous?.pause()
    this.update({ ...this.idle, ...this.keptState() })
  }
}

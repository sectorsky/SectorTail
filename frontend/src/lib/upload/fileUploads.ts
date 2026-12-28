// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Uploads of the file manager. Several can run at once, into the same server or different ones.
 * JA: ファイルマネージャーのアップロード。同じサーバーにも別のサーバーにも、同時に複数を実行できる。
 */
import { fileApi } from '@/lib/api'
import type { UploadSource } from './sourceFiles'
import { toTotals } from './batchSender'
import { IDLE_UPLOAD, toUploadError, UploadJob, type UploadState } from './uploadJob'

export type ConflictPolicy = 'overwrite' | 'skip' | 'keep_both'
export type BlockedReason = 'launch' | 'reserved' | 'link' | 'folder' | 'parent'

/** EN: What stands in the way at the destination. Only the first names are listed. JA: 送り先で支障になるもの。名前は先頭の一部だけが入る。 */
export interface UploadReview {
  conflicts: number
  conflict_names: string[]
  blocked: number
  blocked_names: [string, BlockedReason][]
}

/** EN: An upload as the server knows it. JA: サーバー側から見たアップロード。 */
export interface ServerUpload {
  id: string
  status: string
  server_id: string
  path: string
  total_files: number
  total_bytes: number
  received_files: number
  received_bytes: number
  attention: { code: string; i18n_key: string; params: Record<string, any> } | null
  can_stop: boolean
  result: { files: number; bytes: number; replaced: number; left_out: number } | null
  kept: { bytes: number; until: string } | null
  storage: { free_bytes: number }
}

export interface FileUploadState extends UploadState {
  review: UploadReview | null
  server: ServerUpload | null
}

const POLL_MS = 700
const POLL_AFTER_ERROR_MS = 5000
const FORGET_AFTER_MS = 8000

export class FileUpload extends UploadJob<FileUploadState> {
  private poll: ReturnType<typeof setTimeout> | null = null

  constructor(readonly key: number, readonly serverId: string, readonly serverName: string, readonly path: string) {
    super({
      create: (files) => fileApi.createUpload(serverId, { path, total_files: files.count, total_bytes: files.bytes }),
      register: (id, page) => fileApi.registerUpload(serverId, id, page),
      skip: (id, ids) => fileApi.skipUpload(serverId, id, ids),
      cancel: (id) => fileApi.cancelUpload(serverId, id),
      url: (id) => `/api/files/${serverId}/uploads/${id}`,
      emptyKey: 'import.folder_empty_error',
      endedKey: 'files.upload_gone',
      acceptsEmptyFolders: true,
    }, { ...IDLE_UPLOAD, review: null, server: null })
  }

  protected takesOver(answer: any): boolean {
    if (answer.review) {
      this.update({ phase: 'question', review: answer.review })
      return true
    }
    this.leaveOut(answer.left_out)
    return this.follow(answer.upload)
  }

  /** EN: Decide once about all files whose name is taken. JA: 名前が使われているファイルすべての扱いを、一度に決める。 */
  async decide(policy: ConflictPolicy): Promise<void> {
    const held = this.state.phase === 'held'
    this.update({ phase: held ? 'placing' : 'preparing', review: null })
    try {
      const { data } = await fileApi.answerUpload(this.serverId, this.state.session.id, policy)
      this.leaveOut(data.left_out)
      this.showTotals(toTotals(data))
      if (!this.follow(data.upload)) await this.send()
    } catch (error) {
      this.failWith(error)
    }
  }

  async place(mode?: 'stop' | 'now'): Promise<void> {
    this.update({ phase: 'placing' })
    try {
      this.follow((await fileApi.placeUpload(this.serverId, this.state.session.id, mode)).data.upload)
    } catch (error) {
      this.update({ phase: 'held', error: toUploadError(error) })
    }
  }

  protected finish(): void {
    this.endSending('placing')
    void this.check()
  }

  /** EN: Show an upload that no longer needs this tab. Returns false while files are still to be sent. JA: このタブを必要としなくなったアップロードを表示する。まだ送るファイルがある間は false を返す。 */
  follow(server: ServerUpload): boolean {
    if (this.poll) clearTimeout(this.poll)
    this.poll = null
    if (server.status === 'completed') this.update({ phase: 'sent', session: server, server, error: null })
    else if (server.status === 'commit_pending' && server.attention) {
      const review = server.attention.code === 'UPLOAD_CONFLICT' ? (server.attention.params as UploadReview) : null
      this.update({ phase: 'held', session: server, server, review, error: null })
    } else if (server.status === 'commit_pending' || server.status === 'processing') {
      this.update({ phase: 'placing', session: server, server })
      this.poll = setTimeout(() => { void this.check() }, POLL_MS)
    } else return false
    return true
  }

  private async check(): Promise<void> {
    try {
      const { data } = await fileApi.getUpload(this.serverId, this.state.session.id)
      if (!this.follow(data)) this.fail({ code: 'IMPORT_INVALID_STATE', i18nKey: 'files.upload_gone', params: {} })
    } catch (error: any) {
      if (error?.response?.status === 404) this.fail({ code: 'IMPORT_NOT_FOUND', i18nKey: 'files.upload_gone', params: {} })
      else this.poll = setTimeout(() => { void this.check() }, POLL_AFTER_ERROR_MS)
    }
  }

  /** EN: Stop sending and remove what was received. The destination stays as it was. JA: 送信を止め、受信済みの分を削除する。送り先は元のまま変わらない。 */
  async discard(): Promise<void> {
    const id: string | undefined = this.state.session?.id
    this.pause()
    if (id && this.state.phase !== 'sent') await this.api.cancel(id)
    this.reset()
  }

  reset(): void {
    if (this.poll) clearTimeout(this.poll)
    this.poll = null
    super.reset()
  }
}

class FileUploads {
  private list: FileUpload[] = []
  private nextKey = 1
  private version = 0
  private shownServer: string | null = null
  private listeners = new Set<() => void>()

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => { this.listeners.delete(listener) }
  }

  /** EN: Changes whenever any upload changes. JA: いずれかのアップロードが変わるたびに変わる値。 */
  getVersion = (): number => this.version
  into = (serverId: string): FileUpload[] => this.list.filter((upload) => upload.serverId === serverId)

  /** EN: Uploads that no file manager on screen shows. JA: 表示中のファイルマネージャーには出ていないアップロード。 */
  elsewhere = (): FileUpload[] => this.list.filter((upload) => upload.serverId !== this.shownServer && upload.getState().phase !== 'idle')

  setShownServer(serverId: string | null): void {
    this.shownServer = serverId
    this.changed()
  }

  private changed = () => {
    this.version += 1
    this.listeners.forEach((listener) => listener())
  }

  private add(serverId: string, serverName: string, path: string): FileUpload {
    const upload = new FileUpload(this.nextKey, serverId, serverName, path)
    this.nextKey += 1
    this.list = [...this.list, upload]
    upload.subscribe(() => {
      this.changed()
      if (upload.getState().phase === 'sent') setTimeout(() => this.forget(upload), FORGET_AFTER_MS)
    })
    return upload
  }

  /** EN: Send files into a folder. Pass an unfinished upload to continue it. JA: フォルダへファイルを送る。続きから送る場合は、終わっていないアップロードを渡す。 */
  start(serverId: string, serverName: string, path: string, source: UploadSource, resume: ServerUpload | null = null): Promise<void> {
    return this.add(serverId, serverName, resume?.path ?? path).choose(source, resume)
  }

  /** EN: Follow an upload that has everything and only waits for the server or an answer. JA: すべて受信済みで、サーバーの処理か答えを待っているだけのアップロードを表示する。 */
  adopt(serverName: string, server: ServerUpload): void {
    this.add(server.server_id, serverName, server.path).follow(server)
  }

  forget(upload: FileUpload): void {
    if (!this.list.includes(upload)) return
    this.list = this.list.filter((item) => item !== upload)
    this.changed()
  }
}

export const fileUploads = new FileUploads()

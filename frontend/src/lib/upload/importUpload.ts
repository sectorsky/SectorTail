// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The upload of the server import: a folder, or one archive.
 * JA: サーバーの取り込みのアップロード。フォルダ、または 1 つの圧縮ファイルを送る。
 */
import { serverApi } from '@/lib/api'
import type { SourceFiles, UploadSource } from './sourceFiles'
import { IDLE_UPLOAD, UploadJob, type UploadState } from './uploadJob'

export interface ImportUploadState extends UploadState {
  kind: 'folder' | 'archive'
  /** EN: The dialog shows the progress itself. JA: ダイアログ自体が進み具合を表示している。 */
  dialogOpen: boolean
}

class ImportUpload extends UploadJob<ImportUploadState> {
  private committed = false

  constructor() {
    super({
      create: (files) => serverApi.importCreateSession(this.state.kind === 'archive'
        ? { import_type: 'archive', file_name: files.path(0), total_bytes: files.bytes }
        : { import_type: 'folder', folder_name: (files.name || 'server').slice(0, 128), total_files: files.count, total_bytes: files.bytes }),
      register: serverApi.importRegisterFiles,
      skip: serverApi.importSkipFiles,
      cancel: serverApi.importCancel,
      url: (id) => `/api/v1/import/sessions/${id}`,
      emptyKey: 'import.folder_empty_error',
      endedKey: 'import.upload_ended',
    }, { ...IDLE_UPLOAD, kind: 'folder', dialogOpen: false })
  }

  protected keptState() {
    return { kind: this.state.kind, dialogOpen: this.state.dialogOpen }
  }

  // EN: The faster ways that the confirmation offers are about folders.
  // JA: 確認画面で示す「より速い方法」は、フォルダのためのもの。
  protected needsConfirmation(files: SourceFiles): boolean {
    return this.state.kind === 'folder' && super.needsConfirmation(files)
  }

  chooseFolder(source: UploadSource, resume: any = null): Promise<void> {
    this.committed = false
    this.update({ kind: 'folder' })
    return this.choose(source, resume)
  }

  async chooseArchive(file: File, resume: any = null): Promise<void> {
    this.committed = false
    this.update({ kind: 'archive' })
    await this.choose({ kind: 'picker', files: [file] }, resume)
    // EN: The server refuses an archive of another size and keeps what it has.
    // JA: サイズの違う圧縮ファイルはサーバーが拒否し、受信済みのデータは残る。
    if (resume && this.state.phase === 'failed' && this.state.error?.code === 'IMPORT_SOURCE_CHANGED') this.update({ phase: 'different', error: null })
  }

  /** EN: Give up what was sent before, and send the chosen files from the start. JA: 以前に送った分をあきらめ、選んだファイルを最初から送る。 */
  async sendAsNew(): Promise<void> {
    if (!this.source) return
    try {
      await this.api.cancel(this.state.session.id)
      this.update({ session: (await this.api.create(this.source)).data })
    } catch (error) {
      return this.failWith(error)
    }
    await this.start()
  }

  protected finish(): void {
    super.finish()
    this.leaveToServer()
  }

  markCommitted(): void {
    this.committed = true
  }

  setDialogOpen(dialogOpen: boolean): void {
    this.update({ dialogOpen })
    this.leaveToServer()
  }

  /** EN: Nothing is left to do in this tab once everything was sent and the import was confirmed. JA: すべて送り終えて取り込みも確定していれば、このタブですることは残っていない。 */
  private leaveToServer(): void {
    if (this.state.phase === 'sent' && this.committed && !this.state.dialogOpen) this.reset()
  }
}

export const importUpload = new ImportUpload()

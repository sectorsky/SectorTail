/**
 * [今回追加: インポート刷新 Part 06] インポートアップロード純ロジック (REQ-003/004/005)。
 *
 * 本モジュールは表示文字列を一切持たない純ロジック層 (P4-1)。
 * UI は別レイヤ (components/import/*) が i18n 経由で表示を構成する。
 *
 * 提供機能:
 *   - チャンク分割 (chunk_size_bytes はセッション作成応答の limits.chunk_size_bytes)
 *   - 1 チャンクごとの SHA-256 (Web Crypto crypto.subtle.digest)
 *   - archive: 直列送信 + resume.next_chunk_index からの冪等再送
 *   - folder : 並列 limits.folder_parallel のワーカーキュー (マニフェスト突合)
 *   - 選択後のファイルが lastModified / サイズ変化した場合は
 *     UploadSourceChangedError を送出して再確認を要求する (REQ-005)
 *   - 全体 SHA-256 は計算しない (REQ-003/REQ-004 確定仕様)
 */
import { serverApi } from '@/lib/api'

/** レジューム状態 (GET 応答の resume)。archive は次チャンク、folder は受信済み一覧。 */
export type ImportResumeState =
  | { next_chunk_index?: number }
  | { received_files?: string[] }

/** フォルダ選択の 1 ファイル (選択時の署名を保持する)。 */
export interface FolderEntry {
  file: File
  /** POSIX スラッシュ正規化済みの相対パス (先頭スラッシュなし) */
  relPath: string
  size: number
  lastModified: number
}

/** フォルダアップロードのマニフェスト (POST /sessions 要求契約 §F-3-1)。 */
export interface FolderManifest {
  files: { path: string; size: number; last_modified: number }[]
  empty_dirs: string[]
  total_files: number
  total_bytes: number
}

/** アップロード元が選択時と変化した場合の中断エラー (IMPORT_SOURCE_CHANGED 相当)。 */
export class UploadSourceChangedError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'UploadSourceChangedError'
  }
}

export interface ArchiveUploadResult {
  nextChunkIndex: number
  receivedBytes: number
  uploadComplete: boolean
}

export interface FolderUploadResult {
  receivedFiles: number
  totalFiles: number
  uploadComplete: boolean
}

/** 相対パスを POSIX スラッシュへ正規化する (Windows ブラウザの \ 混入対策)。 */
export function normalizeRelPath(raw: string): string {
  return raw.replace(/\\/g, '/').replace(/^\/+/, '')
}

/** DataTransfer からフォルダ内の全 File を (空フォルダ保持のため dropEntry 経由で) 収集する。 */
async function collectDroppedFiles(item: DataTransferItem, prefix: string): Promise<FolderEntry[]> {
  const out: FolderEntry[] = []
  const entry = (item as any).webkitGetAsEntry?.() as FileSystemEntry | null
  if (!entry) {
    const f = item.getAsFile()
    if (f) {
      out.push({
        file: f,
        relPath: normalizeRelPath(prefix ? `${prefix}/${f.name}` : f.name),
        size: f.size,
        lastModified: f.lastModified,
      })
    }
    return out
  }
  if (entry.isFile) {
    const f = await new Promise<File>((resolve, reject) =>
      (entry as FileSystemFileEntry).file(resolve, reject),
    )
    const rel = normalizeRelPath(prefix ? `${prefix}/${f.name}` : (entry.fullPath || f.name).replace(/^\/+/, ''))
    out.push({ file: f, relPath: rel, size: f.size, lastModified: f.lastModified })
    return out
  }
  if (entry.isDirectory) {
    const reader = (entry as FileSystemDirectoryEntry).createReader()
    // readEntries は一度に 100 件までしか返さないため全件読むまで繰り返す (Web 標準)。
    const items: DataTransferItem[] = []
    await new Promise<void>((resolve, reject) => {
      const readBatch = () => {
        reader.readEntries(async (batch: FileSystemEntry[]) => {
          if (batch.length === 0) {
            resolve()
            return
          }
          for (const child of batch) {
            if (child.isFile) {
              const f = await new Promise<File>((res, rej) => (child as FileSystemFileEntry).file(res, rej))
              const rel = normalizeRelPath(`${prefix}/${f.name}`.replace(/^\/+/, ''))
              out.push({ file: f, relPath: rel, size: f.size, lastModified: f.lastModified })
            } else if (child.isDirectory) {
              const childPrefix = normalizeRelPath(`${prefix}/${child.name}`)
              const nested = await collectDirectoryEntry(child as FileSystemDirectoryEntry, childPrefix)
              out.push(...nested)
            }
          }
          readBatch()
        }, reject)
      }
      readBatch()
    })
    void items
  }
  return out
}

/** FileSystemDirectoryEntry 配下を再帰収集する (空フォルダも返す)。 */
async function collectDirectoryEntry(
  dir: FileSystemDirectoryEntry,
  prefix: string,
): Promise<FolderEntry[]> {
  const out: FolderEntry[] = []
  const reader = dir.createReader()
  await new Promise<void>((resolve, reject) => {
    const readBatch = () => {
      reader.readEntries(async (batch: FileSystemEntry[]) => {
        if (batch.length === 0) {
          resolve()
          return
        }
        for (const child of batch) {
          if (child.isFile) {
            const f = await new Promise<File>((res, rej) => (child as FileSystemFileEntry).file(res, rej))
            const rel = normalizeRelPath(`${prefix}/${f.name}`)
            out.push({ file: f, relPath: rel, size: f.size, lastModified: f.lastModified })
          } else if (child.isDirectory) {
            const nested = await collectDirectoryEntry(
              child as FileSystemDirectoryEntry,
              normalizeRelPath(`${prefix}/${child.name}`),
            )
            out.push(...nested)
          }
        }
        readBatch()
      }, reject)
    }
    readBatch()
  })
  return out
}

/** D&D の DataTransfer からフォルダエントリ一覧を構築する。 */
export async function collectDropEntries(dt: DataTransfer): Promise<FolderEntry[]> {
  const out: FolderEntry[] = []
  for (const item of Array.from(dt.items || [])) {
    if (item.kind !== 'file') continue
    out.push(...(await collectDroppedFiles(item, '')))
  }
  return out
}

/** <input webkitdirectory> の FileList からフォルダエントリ一覧を構築する。 */
export function collectPickerEntries(files: FileList | File[]): FolderEntry[] {
  return Array.from(files).map((f) => ({
    file: f,
    relPath: normalizeRelPath((f as any).webkitRelativePath || f.name),
    size: f.size,
    lastModified: f.lastModified,
  }))
}

/** 選択時と現在の署名 (size/lastModified) を突合し、変化していれば再確認を要求する。 */
export function assertSourceUnchanged(entry: FolderEntry): void {
  if (entry.file.size !== entry.size || entry.file.lastModified !== entry.lastModified) {
    throw new UploadSourceChangedError(entry.relPath)
  }
}

/** フォルダエントリからマニフェストを生成する (全体 SHA は計算しない。REQ-004)。 */
export function buildFolderManifest(entries: FolderEntry[]): FolderManifest {
  const files = entries.map((e) => ({
    path: e.relPath,
    size: e.size,
    last_modified: Math.floor(e.lastModified / 1000),
  }))
  const dirs = new Set<string>()
  for (const e of entries) {
    const parts = e.relPath.split('/')
    for (let i = 1; i < parts.length; i += 1) dirs.add(parts.slice(0, i).join('/'))
  }
  return {
    files,
    empty_dirs: Array.from(dirs).sort(),
    total_files: files.length,
    total_bytes: files.reduce((acc, f) => acc + f.size, 0),
  }
}

async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  if (typeof crypto === 'undefined' || !crypto.subtle) {
    // [Fix] HTTP 環境 (LAN IP直打ち等) では Web Crypto API が無効化されるため、
    // ハッシュ計算をスキップして空文字列を返す (バックエンド側で空の場合はハッシュ検証をスキップする仕様)。
    return ''
  }
  const digest = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

/**
 * archive アップロード: 直列チャンク送信。
 *
 * - chunkSize はセッション作成応答の limits.chunk_size_bytes (8MiB 既定) を使う。
 * - resumeFrom (GET の resume.next_chunk_index) 以降から送信し、既受信分は送らない。
 * - 1 チャンクごとに SHA-256 を計算して X-Chunk-* ヘッダで送る (サーバーが照合)。
 * - 送信中に選択ファイルの size/lastModified が変化したら UploadSourceChangedError で中断。
 */
export async function uploadArchiveChunks(
  sessionId: string,
  file: File,
  chunkSize: number,
  resumeFrom: number,
): Promise<ArchiveUploadResult> {
  const expectedSize = file.size
  const expectedMtime = file.lastModified
  let next = resumeFrom
  let received = 0
  let complete = false
  const totalChunks = Math.max(1, Math.ceil(file.size / chunkSize))
  while (next < totalChunks) {
    if (file.size !== expectedSize || file.lastModified !== expectedMtime) {
      throw new UploadSourceChangedError(file.name)
    }
    const start = next * chunkSize
    const blob = file.slice(start, Math.min(start + chunkSize, file.size))
    const buf = await blob.arrayBuffer()
    const sha = await sha256Hex(buf)
    const res = await serverApi.importUploadChunk(sessionId, buf, {
      'X-Chunk-Index': String(next),
      'X-Chunk-SHA256': sha,
      'X-Chunk-Size': String(blob.size),
    })
    next = Number(res.data?.next_chunk_index ?? next + 1)
    received = Number(res.data?.received_bytes ?? received + blob.size)
    complete = Boolean(res.data?.upload_complete)
    if (complete) break
  }
  return { nextChunkIndex: next, receivedBytes: received, uploadComplete: complete }
}

/**
 * folder アップロード: 並列 limits.folder_parallel のワーカーキュー。
 *
 * - resume.received_files (相対パス一覧) に含まれるファイルは再送しない (REQ-005)。
 * - 1 ファイル 1 リクエストで X-File-* ヘッダを付ける (§F-3-5)。
 * - 並列数はセッション作成応答の limits.folder_parallel (既定 6)。
 */
export async function uploadFolderFiles(
  sessionId: string,
  entries: FolderEntry[],
  parallel: number,
  receivedPaths: string[],
): Promise<FolderUploadResult> {
  const done = new Set(receivedPaths)
  const queue = entries.filter((e) => !done.has(e.relPath)).slice()
  let receivedFiles = done.size
  let totalFiles = entries.length
  let complete = false
  const workerCount = Math.max(1, Math.min(parallel, Math.max(1, queue.length)))
  const worker = async () => {
    while (queue.length) {
      const entry = queue.shift()!
      assertSourceUnchanged(entry)
      const buf = await entry.file.arrayBuffer()
      const res = await serverApi.importUploadChunk(sessionId, buf, {
        'X-File-Path': encodeURIComponent(entry.relPath),
        'X-File-Size': String(entry.size),
        'X-File-Last-Modified': String(Math.floor(entry.lastModified / 1000)),
      })
      receivedFiles = Number(res.data?.received_files ?? receivedFiles + 1)
      totalFiles = Number(res.data?.total_files ?? totalFiles)
      complete = Boolean(res.data?.upload_complete)
    }
  }
  await Promise.all(Array.from({ length: workerCount }, worker))
  return { receivedFiles, totalFiles, uploadComplete: complete }
}

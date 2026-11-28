// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chunked archive upload client, folder manifest hashing, and transfer resume coordinator.
 * JA: チャンク分割アーカイブアップロード、フォルダマニフェスト生成、および中断再開制御クライアント。
 */

import { serverApi } from '@/lib/api'

/**
 * EN: Resume state tracking next chunk index for archives or received files for folders.
 * JA: アーカイブの次回チャンクインデックスまたはフォルダの受信済み一覧を保持する再開状態。
 */
export type ImportResumeState =
  | { next_chunk_index?: number }
  | { received_files?: string[] }

/**
 * EN: Single file entry within folder selection retaining selection-time signature.
 * JA: 選択時の署名メタデータを保持するフォルダ選択ファイルエントリ。
 */
export interface FolderEntry {
  file: File
/**
 * EN: POSIX-normalized relative path without leading slashes.
 * JA: 先頭スラッシュを除去したPOSIX正規化済み相対パス。
 */
  relPath: string
  size: number
  lastModified: number
}

/**
 * EN: Folder upload manifest contract listing files, sizes, and relative paths.
 * JA: 相対パスとファイルサイズを一覧化するフォルダアップロードマニフェスト。
 */
export interface FolderManifest {
  files: { path: string; size: number; last_modified: number }[]
  empty_dirs: string[]
  total_files: number
  total_bytes: number
}

/**
 * EN: Error thrown when source files change after initial folder selection.
 * JA: フォルダ選択後にファイルサイズや更新日時が変更された場合に送出されるエラー。
 */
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

/**
 * EN: Normalize relative paths to forward slashes for cross-platform compatibility.
 * JA: クロスプラットフォーム互換性のため相対パスをスラッシュ区切りへ正規化する。
 */
export function normalizeRelPath(raw: string): string {
  return raw.replace(/\\/g, '/').replace(/^\/+/, '')
}

/**
 * EN: Extract all files from DataTransfer including empty directory representations.
 * JA: 空ディレクトリ表現を含めてDataTransferから全ファイルを抽出する。
 */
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

/**
 * EN: Recursively scan FileSystemDirectoryEntry tree including empty directories.
 * JA: 空ディレクトリを含めてFileSystemDirectoryEntry配下を再帰的に走査する。
 */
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

/**
 * EN: Construct folder entry list from drag-and-drop DataTransfer items.
 * JA: ドラッグ＆ドロップのDataTransfer項目からフォルダエントリ一覧を構築する。
 */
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

/**
 * EN: Compare current file signatures against selection snapshot to detect modifications.
 * JA: 選択時のスナップショットと現在の署名を突合して変更を検知する。
 */
export function assertSourceUnchanged(entry: FolderEntry): void {
  if (entry.file.size !== entry.size || entry.file.lastModified !== entry.lastModified) {
    throw new UploadSourceChangedError(entry.relPath)
  }
}

/**
 * EN: Generate folder manifest payload from collected folder entries.
 * JA: 収集されたフォルダエントリからマニフェストペイロードを生成する。
 */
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
    // EN: Return empty string when Web Crypto API is unavailable in non-secure HTTP contexts.
    // JA: 非セキュアな HTTP 環境等で Web Crypto API が使用できない場合、空文字列を返してバックエンド側の検証に委ねる。
    return ''
  }
  const digest = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

/**
 * EN: Sequentially upload archive chunks reporting progress and supporting resume.
 * JA: 進捗通知および中断再開をサポートしながらアーカイブチャンクを直列アップロードする。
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
 * EN: Concurrently upload folder files using a parallel worker queue.
 * JA: 並列ワーカーキューを用いてフォルダ内の全ファイルを並列アップロードする。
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

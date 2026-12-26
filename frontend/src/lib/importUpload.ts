// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Chunked archive upload client. Folders are sent by lib/import instead.
 * JA: 圧縮ファイルを分割して送るクライアント。フォルダの送信は lib/import が担当する。
 */

import { serverApi } from '@/lib/api'

/**
 * EN: Error thrown when the chosen file changes while it is being sent.
 * JA: 送信中に、選択したファイルが変更された場合に送出されるエラー。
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

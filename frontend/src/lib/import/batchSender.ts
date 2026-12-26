// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sends the queued files with a few parallel requests. File contents go from the disk to the network without being
 *     loaded into the page, and a failure is traced either to the connection or to individual files.
 * JA: キューのファイルを、少数の並列リクエストで送る。ファイルの中身はページに読み込まず、ディスクから直接送る。
 *     失敗したときは、通信の問題か、個別のファイルの問題かを切り分ける。
 */
import { buildCsrfHeaders, getApiBase } from '@/lib/api'
import { BatchQueue, type BatchPart, type OutgoingFile } from './batchQueue'

export interface TransferTotals {
  receivedFiles: number
  receivedBytes: number
  totalFiles: number
  totalBytes: number
  complete: boolean
}

export type StopReason = 'network' | 'signed_out' | 'storage' | 'too_large' | 'ended' | 'changed'

export interface SenderEvents {
  onProgress: (totals: TransferTotals) => void
  onUnsent: (item: OutgoingFile) => void
  /** EN: Whether the connection is being retried. JA: 接続をやり直しているかどうか。 */
  onWaiting: (waiting: boolean) => void
}

const MAX_PARALLEL = 4
const MIN_BATCH_BYTES = 256 * 1024
const FIRST_BATCH_BYTES = 1024 * 1024
const FAST_REQUEST_MS = 1500
const SLOW_REQUEST_MS = 8000
const MAX_RETRY_DELAY_MS = 30_000
const GIVE_UP_AFTER_MS = 10 * 60_000
const REQUEST_TIMEOUT_MS = 5 * 60_000

/** EN: 4-byte header length, JSON list of [file id, offset, length], then the data. JA: 4 バイトのヘッダー長、[ファイル ID, 位置, 長さ] の JSON、データの順に並べる。 */
export function buildBatchBody(batch: BatchPart[]): Blob {
  const header = new TextEncoder().encode(JSON.stringify(batch.map((part) => [part.item.id, part.offset, part.length])))
  const size = new DataView(new ArrayBuffer(4))
  size.setUint32(0, header.length)
  return new Blob([size.buffer, header, ...batch.map((part) => part.item.file.slice(part.offset, part.offset + part.length))])
}

async function findUnreadable(batch: BatchPart[]): Promise<Set<number>> {
  const unreadable = new Set<number>()
  for (const { item, offset, length } of batch) {
    try {
      await item.file.slice(offset, offset + length).arrayBuffer()
    } catch {
      unreadable.add(item.id)
    }
  }
  return unreadable
}

export function toTotals(data: any): TransferTotals {
  return {
    receivedFiles: data.received_files,
    receivedBytes: data.received_bytes,
    totalFiles: data.total_files,
    totalBytes: data.total_bytes,
    complete: data.upload_complete,
  }
}

export class BatchSender {
  private queue: BatchQueue
  private running = new Set<AbortController>()
  private stopped: StopReason | 'paused' | null = null
  private failingSince = 0
  private attempts = 0
  private received = 0
  private sleeping = new Set<() => void>()

  constructor(
    private sessionId: string,
    files: OutgoingFile[],
    private limits: { batchBytes: number; parallel: number },
    private events: SenderEvents,
  ) {
    this.queue = new BatchQueue(files, Math.min(FIRST_BATCH_BYTES, limits.batchBytes))
  }

  /** EN: Resolves when everything was sent, or with the reason for stopping. JA: すべて送り終えるか、止まった理由とともに完了する。 */
  async run(): Promise<StopReason | 'paused' | null> {
    this.stopped = null
    this.failingSince = 0
    this.attempts = 0
    const parallel = Math.max(1, Math.min(MAX_PARALLEL, this.limits.parallel))
    await Promise.all(Array.from({ length: parallel }, () => this.work()))
    return this.stopped
  }

  pause(): void {
    this.stop('paused')
  }

  /** EN: Skip the remaining wait before the next attempt. JA: 次の試行までの待ち時間を省く。 */
  retryNow(): void {
    this.sleeping.forEach((resume) => resume())
  }

  private stop(reason: StopReason | 'paused'): void {
    if (this.stopped) return
    this.stopped = reason
    this.running.forEach((request) => request.abort())
    this.retryNow()
  }

  private async work(): Promise<void> {
    while (!this.stopped && !this.queue.finished) {
      const batch = this.queue.next()
      if (batch) await this.send(batch)
      else await this.sleep(50)
    }
  }

  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => {
      const resume = () => {
        clearTimeout(timer)
        this.sleeping.delete(resume)
        resolve()
      }
      const timer = setTimeout(resume, ms)
      this.sleeping.add(resume)
    })
  }

  private async send(batch: BatchPart[]): Promise<void> {
    const request = new AbortController()
    const timer = setTimeout(() => request.abort(), REQUEST_TIMEOUT_MS)
    this.running.add(request)
    const startedAt = Date.now()
    try {
      const response = await fetch(`${getApiBase()}/api/v1/import/sessions/${this.sessionId}/batch`, {
        method: 'PUT',
        credentials: 'include',
        headers: buildCsrfHeaders('PUT', { 'Content-Type': 'application/octet-stream' }),
        body: buildBatchBody(batch),
        signal: request.signal,
      })
      const data = await response.json().catch(() => null)
      if (response.ok && data) {
        this.accept(batch, data)
        return this.adjustSize(Date.now() - startedAt)
      }
      return await this.reject(batch, response.status, data?.detail)
    } catch {
      if (this.stopped) return this.queue.settle(batch, false)
      const unreadable = await findUnreadable(batch)
      if (unreadable.size > 0) return this.drop(batch, unreadable, false)
      return this.retryLater(batch)
    } finally {
      clearTimeout(timer)
      this.running.delete(request)
    }
  }

  private accept(batch: BatchPart[], data: any): void {
    if (this.attempts > 0) {
      this.attempts = 0
      this.failingSince = 0
      this.events.onWaiting(false)
      this.retryNow()
    }
    this.drop(batch, new Set((data.failed as [number, string][]).map(([id]) => id)), true)
    // EN: Answers of parallel requests can arrive out of order. Never let the progress go back.
    // JA: 並列リクエストの応答は前後することがある。進み具合が戻って見えないようにする。
    if (data.received_bytes >= this.received) {
      this.received = data.received_bytes
      this.events.onProgress(toTotals(data))
    }
  }

  /**
   * EN: Fit the request size to the connection. Slow ones report progress more often and lose less when cut off, and
   *     fast ones spend less time waiting for answers.
   * JA: 1 回の量を回線に合わせる。遅い回線では進み具合をこまめに示し、途切れたときの無駄を減らす。速い回線では
   *     応答を待つ時間を減らす。
   */
  private adjustSize(elapsedMs: number): void {
    const size = this.queue.batchBytes
    if (elapsedMs < FAST_REQUEST_MS) this.queue.resize(Math.min(this.limits.batchBytes, size * 2))
    else if (elapsedMs > SLOW_REQUEST_MS && size > MIN_BATCH_BYTES) this.queue.resize(Math.floor(size / 2))
  }

  private drop(batch: BatchPart[], ids: ReadonlySet<number>, accepted: boolean): void {
    this.queue.settle(batch, accepted, ids)
    for (const { item } of batch) if (ids.has(item.id)) this.events.onUnsent(item)
  }

  private async reject(batch: BatchPart[], status: number, detail: any): Promise<void> {
    const code = typeof detail === 'object' ? detail?.code : undefined
    if (status === 409 && code === 'IMPORT_CHUNK_ORDER') {
      const part = batch.find(({ item }) => item.id === detail.params?.file_id)
      if (part) part.item.received = Number(detail.params.expected)
      return this.retryLater(batch)
    }
    this.queue.settle(batch, false)
    if (status === 413 && this.queue.batchBytes / 2 >= MIN_BATCH_BYTES) {
      // EN: A proxy accepts less than SectorTail does. Stay below its limit from now on.
      // JA: 途中のプロキシの上限が SectorTail より小さい。以後はその上限を超えないようにする。
      this.limits.batchBytes = Math.floor(this.queue.batchBytes / 2)
      return this.queue.resize(this.limits.batchBytes)
    }
    if (status === 401) this.stop('signed_out')
    else if (status === 413) this.stop('too_large')
    else if (status === 507) this.stop('storage')
    else if (code === 'IMPORT_SOURCE_CHANGED' || code === 'IMPORT_MANIFEST_MISMATCH') this.stop('changed')
    else if (status >= 400 && status < 500 && status !== 408 && status !== 429) this.stop('ended')
    else await this.waitForRetry()
  }

  private async retryLater(batch: BatchPart[]): Promise<void> {
    this.queue.settle(batch, false)
    await this.waitForRetry()
  }

  private async waitForRetry(): Promise<void> {
    this.failingSince ||= Date.now()
    if (Date.now() - this.failingSince > GIVE_UP_AFTER_MS) return this.stop('network')
    this.attempts += 1
    this.events.onWaiting(true)
    await this.sleep(Math.min(MAX_RETRY_DELAY_MS, 500 * 2 ** Math.min(this.attempts, 10)))
  }
}

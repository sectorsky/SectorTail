// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Decides what the next request carries: many small files together, or one part of a large file.
 * JA: 次のリクエストで送る内容を決める。小さなファイルはまとめ、大きなファイルは 1 つの部分を送る。
 */

export interface OutgoingFile {
  id: number
  path: string
  file: File
  received: number
}

export interface BatchPart {
  item: OutgoingFile
  offset: number
  length: number
}

export const MAX_BATCH_FILES = 500

export class BatchQueue {
  private small: OutgoingFile[] = []
  private large: OutgoingFile[] = []
  private inFlight = 0
  private takeLargeNext = true

  constructor(files: OutgoingFile[], private maxBytes: number) {
    // EN: Files are taken from the end of the lists, so reverse them to send in the original order.
    // JA: 一覧の末尾から取り出すため、元の順に送れるよう逆順で入れる。
    for (let index = files.length - 1; index >= 0; index -= 1) this.add(files[index])
  }

  private add(item: OutgoingFile): void {
    const list = item.file.size - item.received > this.maxBytes ? this.large : this.small
    list.push(item)
  }

  get finished(): boolean {
    return this.inFlight === 0 && this.small.length === 0 && this.large.length === 0
  }

  /** EN: Null when nothing can start until a running request ends. JA: 実行中のリクエストが終わるまで始められない場合は null。 */
  next(): BatchPart[] | null {
    const takeLarge = this.large.length > 0 && (this.takeLargeNext || this.small.length === 0)
    this.takeLargeNext = !takeLarge
    const batch = takeLarge ? this.takePart() : this.takeFiles()
    if (batch.length === 0) return null
    this.inFlight += 1
    return batch
  }

  private takePart(): BatchPart[] {
    // EN: The file leaves the queue until its part is answered, because parts must arrive in order.
    // JA: 部分は順番どおりに届く必要があるため、応答があるまでそのファイルをキューから外しておく。
    const item = this.large.pop()!
    return [{ item, offset: item.received, length: Math.min(this.maxBytes, item.file.size - item.received) }]
  }

  private takeFiles(): BatchPart[] {
    const batch: BatchPart[] = []
    let bytes = 0
    while (this.small.length > 0 && batch.length < MAX_BATCH_FILES) {
      const item = this.small[this.small.length - 1]
      const length = item.file.size - item.received
      if (batch.length > 0 && bytes + length > this.maxBytes) break
      batch.push({ item, offset: item.received, length })
      bytes += length
      this.small.pop()
    }
    return batch
  }

  /** EN: Ends a request. Listed files are dropped, and the rest continues from what was received. JA: リクエストを終える。指定したファイルは外し、残りは受信済みの位置から続ける。 */
  settle(batch: BatchPart[], accepted: boolean, dropped: ReadonlySet<number> = new Set()): void {
    this.inFlight -= 1
    for (let index = batch.length - 1; index >= 0; index -= 1) {
      const { item, offset, length } = batch[index]
      if (dropped.has(item.id)) continue
      if (accepted) item.received = offset + length
      if (!accepted || item.received < item.file.size) this.add(item)
    }
  }

  get batchBytes(): number {
    return this.maxBytes
  }

  /** EN: Changes how much the next requests carry. JA: 次のリクエストからの、1 回の量を変える。 */
  resize(maxBytes: number): void {
    if (maxBytes === this.maxBytes) return
    this.maxBytes = maxBytes
    const waiting = [...this.large, ...this.small]
    this.large = []
    this.small = []
    waiting.forEach((item) => this.add(item))
  }
}

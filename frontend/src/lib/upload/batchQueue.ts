// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Decides what the next request carries: many small files together, or one part of a large file. Files are known by
 *     their position in the chosen files, which keeps the queue small for very long lists.
 * JA: 次のリクエストで送る内容を決める。小さなファイルはまとめ、大きなファイルは 1 つの部分を送る。ファイルは
 *     選ばれたファイルの中の番号で扱い、非常に長い一覧でもキューが小さく済むようにする。
 */

export interface BatchPart {
  index: number
  offset: number
  length: number
}

export const MAX_BATCH_FILES = 500

export class BatchQueue {
  private small: number[] = []
  private large: number[] = []
  private inFlight = 0
  private takeLargeNext = true

  /** EN: "received" holds the files that were sent in part. JA: received には、途中まで送ったファイルを入れる。 */
  constructor(files: number[], private sizeOf: (index: number) => number, private received: Map<number, number>, private maxBytes: number) {
    this.fill(files)
  }

  private fill(files: number[]): void {
    // EN: Files are taken from the end of the lists, so reverse them to send in the original order.
    // JA: 一覧の末尾から取り出すため、元の順に送れるよう逆順で入れる。
    for (let position = files.length - 1; position >= 0; position -= 1) this.add(files[position])
  }

  private remaining(index: number): number {
    return this.sizeOf(index) - this.offsetOf(index)
  }

  private offsetOf(index: number): number {
    return this.received.get(index) ?? 0
  }

  private add(index: number): void {
    const list = this.remaining(index) > this.maxBytes ? this.large : this.small
    list.push(index)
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
    const index = this.large.pop()!
    return [{ index, offset: this.offsetOf(index), length: Math.min(this.maxBytes, this.remaining(index)) }]
  }

  private takeFiles(): BatchPart[] {
    const batch: BatchPart[] = []
    let bytes = 0
    while (this.small.length > 0 && batch.length < MAX_BATCH_FILES) {
      const index = this.small[this.small.length - 1]
      const length = this.remaining(index)
      if (batch.length > 0 && bytes + length > this.maxBytes) break
      batch.push({ index, offset: this.offsetOf(index), length })
      bytes += length
      this.small.pop()
    }
    return batch
  }

  /** EN: Ends a request. Listed files are dropped, and the rest continues from what was received. JA: リクエストを終える。指定したファイルは外し、残りは受信済みの位置から続ける。 */
  settle(batch: BatchPart[], accepted: boolean, dropped: ReadonlySet<number> = new Set()): void {
    this.inFlight -= 1
    for (let position = batch.length - 1; position >= 0; position -= 1) {
      const { index, offset, length } = batch[position]
      if (dropped.has(index)) continue
      const complete = accepted && offset + length >= this.sizeOf(index)
      if (complete) this.received.delete(index)
      else {
        if (accepted) this.received.set(index, offset + length)
        this.add(index)
      }
    }
  }

  continueFrom(index: number, offset: number): void {
    this.received.set(index, offset)
  }

  get batchBytes(): number {
    return this.maxBytes
  }

  /** EN: Changes how much the next requests carry. JA: 次のリクエストからの、1 回の量を変える。 */
  resize(maxBytes: number): void {
    if (maxBytes === this.maxBytes) return
    this.maxBytes = maxBytes
    const waiting = [...this.small].reverse().concat([...this.large].reverse())
    this.large = []
    this.small = []
    this.fill(waiting)
  }
}

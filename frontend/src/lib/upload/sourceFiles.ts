// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The files chosen for an upload. Counting goes one file at a time, so progress is visible and huge folders do not
 *     block the page. Only names, sizes, and dates are kept, because holding an open file object for each of several
 *     hundred thousand files takes gigabytes; a file is opened again when it is its turn to be sent.
 * JA: アップロードのために選ばれたファイル。1 つずつ数えるため、進み具合を表示でき、巨大なフォルダでも画面が固まら
 *     ない。保持するのは名前・サイズ・日時だけにする。数十万ファイルの分のファイルオブジェクトを持ち続けると、
 *     メモリを数 GB 使うため、ファイルは送る順番が来たときに開き直す。
 */

/** EN: Entry of the directory picker, which TypeScript does not describe completely. JA: TypeScript の型定義が不完全な、フォルダ選択の項目。 */
export interface DirectoryHandle {
  kind: 'directory'
  name: string
  values: () => AsyncIterable<DirectoryHandle | FileHandle>
  getFileHandle: (name: string) => Promise<FileHandle>
}
interface FileHandle {
  kind: 'file'
  name: string
  getFile: () => Promise<File>
}

/** EN: How the files were chosen. JA: ファイルの選び方。 */
export type UploadSource =
  | { kind: 'drop'; entries: FileSystemEntry[] }
  | { kind: 'handle'; handle: DirectoryHandle }
  | { kind: 'picker'; files: File[] }

export interface SourceFiles {
  /** EN: Name of the chosen folder, or empty when files were chosen directly. JA: 選ばれたフォルダの名前。ファイルを直接選んだ場合は空。 */
  readonly name: string
  readonly count: number
  readonly bytes: number
  readonly emptyDirs: string[]
  path: (index: number) => string
  size: (index: number) => number
  /** EN: Modification time in seconds. JA: 更新日時（秒）。 */
  mtime: (index: number) => number
  /** EN: False when the browser could not open the file while counting. JA: 数えたときにブラウザが開けなかったファイルは false。 */
  readable: (index: number) => boolean
  /** EN: Null when the file cannot be opened any more or has changed since it was counted. JA: 開けなくなったか、数えた後に変わった場合は null。 */
  open: (index: number) => Promise<File | null>
  /** EN: Count the file again after a failure. JA: 失敗した後に、ファイルを数え直す。 */
  recount: (index: number) => Promise<void>
}

const PROGRESS_INTERVAL_MS = 150
/** EN: Files opened at the same time while counting. JA: 数えるときに同時に開くファイルの数。 */
const PARALLEL_OPENS = 64

/** EN: Forward slashes without a leading one. JA: 先頭のスラッシュを除いた、スラッシュ区切りのパス。 */
export function normalizeRelPath(raw: string): string {
  return raw.replace(/\\/g, '/').replace(/^\/+/, '')
}

/** EN: Must be called while the drop event is being handled, because the browser clears it afterwards. JA: ブラウザが後で内容を消すため、ドロップの処理中に呼び出す必要がある。 */
export function readDroppedEntries(transfer: DataTransfer): FileSystemEntry[] {
  return Array.from(transfer.items)
    .map((item) => (item.kind === 'file' ? item.webkitGetAsEntry?.() ?? null : null))
    .filter((entry): entry is FileSystemEntry => entry !== null)
}

const secondsOf = (file: File) => Math.floor(file.lastModified / 1000)

class PickedFiles implements SourceFiles {
  readonly emptyDirs: string[] = []
  readonly bytes: number
  readonly name: string

  constructor(private files: File[]) {
    this.bytes = files.reduce((sum, file) => sum + file.size, 0)
    this.name = folderOf(files.length > 0 ? this.path(0) : '')
  }

  get count() { return this.files.length }
  path = (index: number) => normalizeRelPath(this.files[index].webkitRelativePath || this.files[index].name)
  size = (index: number) => this.files[index].size
  mtime = (index: number) => secondsOf(this.files[index])
  readable = () => true
  open = async (index: number) => this.files[index]
  recount = async () => undefined
}

interface Folder {
  prefix: string
  open: (name: string) => Promise<File>
}

class CountedFiles implements SourceFiles {
  readonly emptyDirs: string[] = []
  bytes = 0
  name = ''
  private folders: Folder[] = []
  private folderOf: number[] = []
  private names: string[] = []
  private sizes: number[] = []
  private times: number[] = []

  get count() { return this.names.length }
  path = (index: number) => this.folders[this.folderOf[index]].prefix + this.names[index]
  size = (index: number) => Math.max(0, this.sizes[index])
  mtime = (index: number) => this.times[index]
  readable = (index: number) => this.sizes[index] >= 0

  open = async (index: number) => {
    const file = await this.folders[this.folderOf[index]].open(this.names[index]).catch(() => null)
    return file && file.size === this.sizes[index] && secondsOf(file) === this.times[index] ? file : null
  }

  recount = async (index: number) => {
    const file = await this.folders[this.folderOf[index]].open(this.names[index]).catch(() => null)
    this.bytes += (file?.size ?? 0) - this.size(index)
    this.sizes[index] = file ? file.size : -1
    this.times[index] = file ? secondsOf(file) : 0
  }

  addFolder(folder: Folder): number {
    return this.folders.push(folder) - 1
  }

  add(folder: number, name: string, file: File | null): void {
    this.folderOf.push(folder)
    this.names.push(name)
    this.sizes.push(file ? file.size : -1)
    this.times.push(file ? secondsOf(file) : 0)
    this.bytes += file?.size ?? 0
  }
}

type Node = FileSystemEntry | DirectoryHandle | FileHandle

const isDirectory = (node: Node): node is FileSystemDirectoryEntry | DirectoryHandle =>
  'kind' in node ? node.kind === 'directory' : node.isDirectory

const openNode = (node: Node): Promise<File> =>
  'getFile' in node && 'kind' in node
    ? (node as FileHandle).getFile()
    : new Promise((resolve, reject) => (node as FileSystemFileEntry).file(resolve, reject))

async function listEntries(directory: FileSystemDirectoryEntry): Promise<FileSystemEntry[]> {
  const reader = directory.createReader()
  const all: FileSystemEntry[] = []
  // EN: Browsers return at most about 100 entries per call, and an empty list at the end.
  // JA: ブラウザは 1 回に 100 件程度しか返さず、終わりに空の一覧を返す。
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) => reader.readEntries(resolve, reject))
    if (batch.length === 0) return all
    for (const entry of batch) all.push(entry)
  }
}

async function listHandles(directory: DirectoryHandle): Promise<Node[]> {
  const all: Node[] = []
  for await (const child of directory.values()) all.push(child)
  return all
}

function folderFrom(node: FileSystemDirectoryEntry | DirectoryHandle, prefix: string): Folder {
  if ('kind' in node) return { prefix, open: async (name) => (await node.getFileHandle(name)).getFile() }
  return {
    prefix,
    open: async (name) => {
      const found = await new Promise<FileSystemEntry | null>((resolve) => {
        if (node.getFile) node.getFile(name, {}, resolve, () => resolve(null))
        else resolve(null)
      })
      // EN: getFile takes a path, so a name with unusual characters may only be found by listing the folder.
      // JA: getFile はパスを受け取るため、特殊な文字を含む名前は、フォルダを一覧しないと見つからないことがある。
      const entry = found ?? (await listEntries(node)).find((child) => child.name === name)
      if (!entry) throw new Error('not found')
      return openNode(entry)
    },
  }
}

const folderOf = (path: string) => (path.includes('/') ? path.split('/')[0] : '')

export async function countFiles(
  source: UploadSource,
  onProgress: (files: number, bytes: number) => void,
  signal: AbortSignal,
): Promise<SourceFiles> {
  if (source.kind === 'picker') {
    const picked = new PickedFiles(source.files)
    onProgress(picked.count, picked.bytes)
    return picked
  }

  const counted = new CountedFiles()
  let reportedAt = 0
  const pending: { node: FileSystemDirectoryEntry | DirectoryHandle; path: string }[] = []
  const visit = async (nodes: Node[], prefix: string, folder: number) => {
    const files: Node[] = []
    for (const node of nodes) {
      if (isDirectory(node)) pending.push({ node, path: prefix + node.name })
      else files.push(node)
    }
    for (let start = 0; start < files.length; start += PARALLEL_OPENS) {
      signal.throwIfAborted()
      const group = files.slice(start, start + PARALLEL_OPENS)
      const opened = await Promise.all(group.map((node) => openNode(node).catch(() => null)))
      group.forEach((node, index) => counted.add(folder, node.name, opened[index]))
      if (Date.now() - reportedAt >= PROGRESS_INTERVAL_MS) {
        reportedAt = Date.now()
        onProgress(counted.count, counted.bytes)
      }
    }
  }

  const roots: Node[] = source.kind === 'handle' ? [source.handle] : source.entries
  const chosen = new Map(roots.map((node) => [node.name, node]))
  await visit(roots, '', counted.addFolder({ prefix: '', open: (name) => openNode(chosen.get(name)!) }))
  // EN: An explicit list instead of recursion keeps deeply nested folders from exhausting the call stack.
  // JA: 再帰ではなく一覧を使い、深い階層のフォルダでも呼び出しの上限に達しないようにする。
  while (pending.length > 0) {
    signal.throwIfAborted()
    const { node, path } = pending.pop()!
    const children: Node[] | null = await ('kind' in node ? listHandles(node) : listEntries(node)).catch(() => null)
    // EN: Report a folder that cannot be opened like a file, so the user decides about it.
    // JA: 開けないフォルダもファイルと同じように扱い、どうするかを利用者が決められるようにする。
    if (children === null) counted.add(counted.addFolder({ prefix: '', open: () => Promise.reject(new Error('folder')) }), path, null)
    else if (children.length === 0) counted.emptyDirs.push(path)
    else await visit(children, `${path}/`, counted.addFolder(folderFrom(node, `${path}/`)))
  }
  signal.throwIfAborted()
  counted.name = roots.length > 0 && isDirectory(roots[0]) ? roots[0].name : ''
  onProgress(counted.count, counted.bytes)
  return counted
}

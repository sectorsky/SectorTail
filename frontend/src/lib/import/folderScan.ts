// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Counts the files of a chosen folder one at a time, so progress is visible and huge folders do not block the page.
 * JA: 選ばれたフォルダのファイルを 1 つずつ数える。進み具合を表示でき、巨大なフォルダでも画面が固まらない。
 */

/** EN: Entry of the directory picker, which TypeScript does not describe completely. JA: TypeScript の型定義が不完全な、フォルダ選択の項目。 */
export interface DirectoryHandle {
  kind: 'directory'
  name: string
  values: () => AsyncIterable<DirectoryHandle | FileHandle>
}
interface FileHandle {
  kind: 'file'
  name: string
  getFile: () => Promise<File>
}

/** EN: How the folder was chosen. JA: フォルダの選び方。 */
export type FolderSource =
  | { kind: 'drop'; entries: FileSystemEntry[] }
  | { kind: 'handle'; handle: DirectoryHandle }
  | { kind: 'picker'; files: FileList | File[] }

type FileOrigin = FileSystemFileEntry | FileHandle

export interface ScannedFile {
  path: string
  /** EN: Missing when the browser could not open the file. JA: ブラウザがファイルを開けなかった場合は空。 */
  file?: File
  /** EN: Allows the file to be opened again after it has changed. JA: 変更された後に、ファイルを開き直すために使う。 */
  origin?: FileOrigin
}

export interface FolderScan {
  name: string
  files: ScannedFile[]
  emptyDirs: string[]
  bytes: number
}

const PROGRESS_INTERVAL_MS = 150
/** EN: Files opened at the same time while counting. JA: 数えるときに同時に開くファイルの数。 */
const PARALLEL_OPENS = 64

/** EN: Forward slashes without a leading one. JA: 先頭のスラッシュを除いた、スラッシュ区切りのパス。 */
export function normalizeRelPath(raw: string): string {
  return raw.replace(/\\/g, '/').replace(/^\/+/, '')
}

export function openFile(origin: FileOrigin): Promise<File> {
  if ('getFile' in origin) return origin.getFile()
  return new Promise((resolve, reject) => origin.file(resolve, reject))
}

/** EN: Must be called while the drop event is being handled, because the browser clears it afterwards. JA: ブラウザが後で内容を消すため、ドロップの処理中に呼び出す必要がある。 */
export function readDroppedEntries(transfer: DataTransfer): FileSystemEntry[] {
  return Array.from(transfer.items)
    .map((item) => (item.kind === 'file' ? item.webkitGetAsEntry?.() ?? null : null))
    .filter((entry): entry is FileSystemEntry => entry !== null)
}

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

async function listHandles(directory: DirectoryHandle): Promise<(DirectoryHandle | FileHandle)[]> {
  const all: (DirectoryHandle | FileHandle)[] = []
  for await (const child of directory.values()) all.push(child)
  return all
}

type Node = FileSystemEntry | DirectoryHandle | FileHandle

const isDirectory = (node: Node): node is FileSystemDirectoryEntry | DirectoryHandle =>
  'kind' in node ? node.kind === 'directory' : node.isDirectory

export async function scanFolder(
  source: FolderSource,
  onProgress: (files: number, bytes: number) => void,
  signal: AbortSignal,
): Promise<FolderScan> {
  const scan: FolderScan = { name: '', files: [], emptyDirs: [], bytes: 0 }
  let reportedAt = 0
  const add = (item: ScannedFile) => {
    scan.files.push(item)
    scan.bytes += item.file?.size ?? 0
    if (Date.now() - reportedAt >= PROGRESS_INTERVAL_MS) {
      reportedAt = Date.now()
      onProgress(scan.files.length, scan.bytes)
    }
  }

  if (source.kind === 'picker') {
    for (const file of Array.from(source.files)) add({ path: normalizeRelPath(file.webkitRelativePath || file.name), file })
  } else {
    const roots: Node[] = source.kind === 'handle' ? [source.handle] : source.entries
    const folders: { node: FileSystemDirectoryEntry | DirectoryHandle; path: string }[] = []
    const visit = async (nodes: Node[], prefix: string) => {
      const files: Node[] = []
      for (const node of nodes) {
        if (isDirectory(node)) folders.push({ node, path: prefix + node.name })
        else files.push(node)
      }
      for (let start = 0; start < files.length; start += PARALLEL_OPENS) {
        signal.throwIfAborted()
        const opened = await Promise.all(files.slice(start, start + PARALLEL_OPENS).map(async (node): Promise<ScannedFile> => {
          const origin = node as FileOrigin
          return { path: prefix + node.name, origin, file: await openFile(origin).catch(() => undefined) }
        }))
        opened.forEach(add)
      }
    }
    await visit(roots, '')
    // EN: An explicit list instead of recursion keeps deeply nested folders from exhausting the call stack.
    // JA: 再帰ではなく一覧を使い、深い階層のフォルダでも呼び出しの上限に達しないようにする。
    while (folders.length > 0) {
      signal.throwIfAborted()
      const { node, path } = folders.pop()!
      const children: Node[] | null = await ('kind' in node ? listHandles(node) : listEntries(node)).catch(() => null)
      // EN: Report a folder that cannot be opened like a file, so the user decides about it.
      // JA: 開けないフォルダもファイルと同じように扱い、どうするかを利用者が決められるようにする。
      if (children === null) add({ path })
      else if (children.length === 0) scan.emptyDirs.push(path)
      else await visit(children, `${path}/`)
    }
  }
  signal.throwIfAborted()
  // EN: Files dropped without their folder leave no folder name to suggest.
  // JA: フォルダではなくファイルを直接ドロップした場合は、候補にできるフォルダ名がない。
  scan.name = scan.files.find((item) => item.path.includes('/'))?.path.split('/')[0] ?? 'server'
  onProgress(scan.files.length, scan.bytes)
  return scan
}

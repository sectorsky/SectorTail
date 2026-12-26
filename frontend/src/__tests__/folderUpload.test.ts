// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests of the folder upload outside React: counting, grouping into requests, retries, pausing, and unreadable files.
 * JA: React の外で動くフォルダのアップロードのテスト。集計・リクエストへの分割・再試行・一時停止・読めないファイルを扱う。
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { api, server } = vi.hoisted(() => ({
  api: {
    importCreateSession: vi.fn(),
    importRegisterFiles: vi.fn(),
    importSkipFiles: vi.fn(),
    importCancel: vi.fn(),
  },
  server: { files: new Map<number, { path: string; size: number; received: number; skipped?: boolean }>() },
}))

vi.mock('@/lib/api', () => ({
  serverApi: api,
  getApiBase: () => '',
  buildCsrfHeaders: (_method: string, extra: Record<string, string>) => extra,
}))
vi.mock('@/lib/logger', () => ({ logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn() } }))

import { BatchQueue, MAX_BATCH_FILES, type OutgoingFile } from '@/lib/import/batchQueue'
import { buildBatchBody } from '@/lib/import/batchSender'
import { scanFolder, type FolderSource } from '@/lib/import/folderScan'
import {
  chooseFolder, getFolderUpload, isLargeFolder, LARGE_FOLDER_BYTES, LARGE_FOLDER_FILES, pauseFolderUpload,
  resetFolderUpload, resumeFolderUpload, retryConnectionNow, retryUnsentFiles, skipUnsentFiles, startFolderUpload,
} from '@/lib/import/folderUpload'

const LIMITS = { chunk_size_bytes: 10, folder_parallel: 3 }

function makeFile(name: string, content: string, readable = true): File {
  const file = new File([content], name, { lastModified: 5000 })
  if (readable) return file
  return Object.assign(file, {
    slice: () => Object.assign(new Blob([content]), { arrayBuffer: () => Promise.reject(new DOMException('gone', 'NotReadableError')) }),
  })
}

type Tree = { [name: string]: Tree | File | null }

function entry(name: string, node: Tree | File | null): any {
  if (node instanceof File) return { name, isDirectory: false, isFile: true, file: (ok: any) => ok(node) }
  if (node === null) return { name, isDirectory: false, isFile: true, file: (_: any, fail: any) => fail(new Error('denied')) }
  return {
    name, isDirectory: true, isFile: false,
    createReader: () => {
      const children = Object.entries(node).map(([key, value]) => entry(key, value))
      return { readEntries: (ok: any) => ok(children.splice(0, 100)) }
    },
  }
}

function handle(name: string, node: Tree | File): any {
  if (node instanceof File) return { kind: 'file', name, getFile: async () => node }
  return { kind: 'directory', name, values: async function* () { for (const [key, value] of Object.entries(node)) yield handle(key, value as Tree) } }
}

const pick = (files: Record<string, File>): FolderSource => ({
  kind: 'picker',
  files: Object.entries(files).map(([path, file]) => Object.defineProperty(file, 'webkitRelativePath', { value: path, configurable: true })),
})

const totals = () => {
  const kept = [...server.files.values()].filter((file) => !file.skipped)
  const done = kept.filter((file) => file.received >= file.size && file.received >= 0)
  return {
    received_files: done.length, received_bytes: kept.reduce((sum, file) => sum + Math.max(0, file.received), 0),
    total_files: kept.length, total_bytes: kept.reduce((sum, file) => sum + file.size, 0), upload_complete: done.length === kept.length,
  }
}

async function acceptBatch(body: Blob): Promise<Response> {
  const bytes = new Uint8Array(await new Response(body).arrayBuffer())
  const length = new DataView(bytes.buffer).getUint32(0)
  const header: [number, number, number][] = JSON.parse(new TextDecoder().decode(bytes.slice(4, 4 + length)))
  expect(bytes.length).toBe(4 + length + header.reduce((sum, part) => sum + part[2], 0))
  for (const [id, offset, size] of header) {
    const file = server.files.get(id)!
    expect(offset).toBe(Math.max(0, file.received))
    file.received = offset + size
  }
  return Response.json({ failed: [], ...totals() })
}

const flush = async (until: () => boolean) => { await vi.waitFor(() => { if (!until()) throw new Error(getFolderUpload().phase) }, { timeout: 3000 }) }

beforeEach(() => {
  server.files.clear()
  api.importCreateSession.mockResolvedValue({ data: { id: 's1', storage: { free_bytes: 1 } } })
  api.importRegisterFiles.mockImplementation(async (_id: string, page: any) => {
    const files = page.files.map(([path, size]: [string, number]) => {
      let id = [...server.files].find(([, file]) => file.path === path)?.[0]
      if (id === undefined) { id = server.files.size + 1; server.files.set(id, { path, size, received: -1 }) }
      return [id, Math.max(0, server.files.get(id)!.received)]
    })
    return { data: { files, limits: LIMITS, ...totals() } }
  })
  api.importSkipFiles.mockImplementation(async (_id: string, ids: number[]) => {
    ids.forEach((id) => { server.files.get(id)!.skipped = true })
    return { data: totals() }
  })
  vi.stubGlobal('fetch', vi.fn((_url: string, init: any) => acceptBatch(init.body)))
})

afterEach(() => {
  resetFolderUpload()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('scanFolder', () => {
  const never = new AbortController().signal

  it('reads every way of choosing a folder the same way', async () => {
    const many = Object.fromEntries(Array.from({ length: 250 }, (_, i) => [`r.${i}.mca`, makeFile(`r.${i}.mca`, 'x')]))
    const tree: Tree = { 'server.properties': makeFile('server.properties', 'a=1'), world: { region: many, none: {} } }
    for (const source of [{ kind: 'drop', entries: [entry('srv', tree)] }, { kind: 'handle', handle: handle('srv', tree) }] as FolderSource[]) {
      const scan = await scanFolder(source, () => undefined, never)
      expect(scan.name).toBe('srv')
      expect(scan.files).toHaveLength(251)
      expect(scan.files.map((file) => file.path)).toContain('srv/world/region/r.249.mca')
      expect(scan.emptyDirs).toEqual(['srv/world/none'])
      expect(scan.bytes).toBe(253)
    }
    const picked = await scanFolder(pick({ 'srv/a.txt': makeFile('a.txt', 'abc') }), () => undefined, never)
    expect(picked).toMatchObject({ name: 'srv', bytes: 3, files: [{ path: 'srv/a.txt' }] })
  })

  it('keeps files and folders that cannot be opened instead of losing them', async () => {
    const locked = { ...entry('locked', {}), createReader: () => ({ readEntries: (_: any, fail: any) => fail(new Error('denied')) }) }
    const scan = await scanFolder({ kind: 'drop', entries: [entry('srv', { 'busy.db': null }), locked] }, () => undefined, never)
    expect(scan.files.map(({ path, file }) => [path, file])).toEqual(expect.arrayContaining([['srv/busy.db', undefined], ['locked', undefined]]))
  })

  it('stops when it is cancelled', async () => {
    const abort = new AbortController()
    abort.abort()
    await expect(scanFolder({ kind: 'drop', entries: [entry('srv', {})] }, () => undefined, abort.signal)).rejects.toThrow()
  })
})

describe('BatchQueue', () => {
  const outgoing = (id: number, size: number, received = 0): OutgoingFile => ({ id, path: `f${id}`, file: makeFile(`f${id}`, 'x'.repeat(size)), received })

  it('groups small files and sends one part of a large file at a time', () => {
    const queue = new BatchQueue([outgoing(1, 4), outgoing(2, 4), outgoing(3, 4), outgoing(4, 25)], 10)
    const large = queue.next()!
    expect(large.map(({ item, offset, length }) => [item.id, offset, length])).toEqual([[4, 0, 10]])
    const small = queue.next()!
    expect(small.map(({ item }) => item.id)).toEqual([1, 2])
    expect(queue.next()!.map(({ item }) => item.id)).toEqual([3])
    expect(queue.next()).toBeNull()
    queue.settle(large, true)
    expect(queue.next()).toMatchObject([{ offset: 10, length: 10 }])
    queue.settle(small, false)
    expect(queue.next()!.map(({ item }) => item.id)).toEqual([1, 2])
    expect(queue.finished).toBe(false)
  })

  it('limits the number of files, includes empty files, and changes the size on request', () => {
    const queue = new BatchQueue(Array.from({ length: MAX_BATCH_FILES + 1 }, (_, i) => outgoing(i, 0)), 10)
    expect(queue.next()).toHaveLength(MAX_BATCH_FILES)
    expect(queue.next()).toHaveLength(1)
    const resized = new BatchQueue([outgoing(1, 10)], 10)
    resized.resize(5)
    expect(resized.next()).toMatchObject([{ offset: 0, length: 5 }])
  })

  it('describes the parts in front of the data', async () => {
    const body = buildBatchBody([{ item: outgoing(7, 5), offset: 1, length: 3 }])
    const text = await new Response(body.slice(4)).text()
    expect(text).toBe('[[7,1,3]]xxx')
  })
})

describe('folder upload', () => {
  it('starts small folders at once and asks before large ones', async () => {
    expect(isLargeFolder(LARGE_FOLDER_FILES, LARGE_FOLDER_BYTES)).toBe(false)
    expect(isLargeFolder(LARGE_FOLDER_FILES + 1, 0)).toBe(true)
    expect(isLargeFolder(1, LARGE_FOLDER_BYTES + 1)).toBe(true)

    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/big': makeFile('big', 'x'.repeat(33)), 'srv/empty': makeFile('empty', '') }))
    expect(getFolderUpload()).toMatchObject({ phase: 'sent', files: 3, receivedFiles: 3, receivedBytes: 38 })
    expect([...server.files.values()].every((file) => file.received === file.size)).toBe(true)

    resetFolderUpload()
    fetchMock().mockClear()
    const huge = Object.defineProperty(makeFile('huge', 'x'), 'size', { value: LARGE_FOLDER_BYTES + 1 })
    await chooseFolder(pick({ 'srv/huge': huge }))
    expect(getFolderUpload().phase).toBe('confirm')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('sends only the rest when a session is continued', async () => {
    server.files.set(1, { path: 'srv/a', size: 5, received: 5 })
    server.files.set(2, { path: 'srv/b', size: 30, received: 20 })
    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/b': makeFile('b', 'x'.repeat(30)) }), { id: 'old' })
    expect(api.importCreateSession).not.toHaveBeenCalled()
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(getFolderUpload().phase).toBe('sent')
  })

  it('retries after a lost connection without giving up the files', async () => {
    fetchMock().mockRejectedValueOnce(new TypeError('Failed to fetch')).mockResolvedValueOnce(new Response('Internal Server Error', { status: 500 }))
    const upload = chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    await flush(() => getFolderUpload().waiting)
    retryConnectionNow()
    await flush(() => fetchMock().mock.calls.length === 2)
    await flush(() => { retryConnectionNow(); return getFolderUpload().phase === 'sent' })
    await upload
    expect(getFolderUpload().waiting).toBe(false)
  })

  it('fits the request size to the connection and to proxies with a low limit', async () => {
    const MiB = 1024 * 1024
    const sizes: number[] = []
    const size = 12 * MiB
    const source = () => pick({ 'srv/big': makeFile('big', 'x'.repeat(size)) })
    const run = async (respond: (bytes: number) => Response | null) => {
      sizes.length = 0
      server.files.clear()
      resetFolderUpload()
      fetchMock().mockImplementation(async (_url: string, init: any) => {
        sizes.push(init.body.size)
        return respond(init.body.size) ?? acceptBatch(init.body)
      })
      await chooseFolder(source())
      expect(getFolderUpload().phase).toBe('sent')
    }
    LIMITS.chunk_size_bytes = 4 * MiB
    try {
      await run(() => null)
      expect(sizes.map((bytes) => Math.floor(bytes / MiB))).toEqual([1, 2, 4, 4, 1])
      await run((bytes) => (bytes > 1.5 * MiB ? new Response('too large', { status: 413 }) : null))
      expect(sizes.filter((bytes) => bytes > 1.5 * MiB)).toHaveLength(1)
    } finally {
      LIMITS.chunk_size_bytes = 10
    }
  })

  it('pauses, and continues from what was received', async () => {
    fetchMock().mockImplementationOnce((_url: string, init: any) => new Promise((_, reject) => {
      init.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
    }))
    const upload = chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    await flush(() => fetchMock().mock.calls.length === 1)
    pauseFolderUpload()
    await upload
    expect(getFolderUpload()).toMatchObject({ phase: 'paused', pausedBy: 'paused' })
    await resumeFolderUpload()
    expect(getFolderUpload().phase).toBe('sent')
  })

  it.each([
    [401, undefined, 'signed_out'],
    [507, 'IMPORT_STORAGE_EXHAUSTED', 'storage'],
    [413, undefined, 'too_large'],
    [409, 'IMPORT_SOURCE_CHANGED', 'changed'],
  ])('stops with a reason the user can act on (%s)', async (status, code, pausedBy) => {
    fetchMock().mockImplementation(async () => Response.json({ detail: { code } }, { status }))
    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(getFolderUpload()).toMatchObject({ phase: 'paused', pausedBy })
    fetchMock().mockImplementation((_url: string, init: any) => acceptBatch(init.body))
    await resumeFolderUpload()
    expect(getFolderUpload().phase).toBe('sent')
  })

  it('reports a session that was cancelled elsewhere', async () => {
    fetchMock().mockImplementation(async () => Response.json({ detail: { code: 'IMPORT_INVALID_STATE' } }, { status: 409 }))
    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(getFolderUpload()).toMatchObject({ phase: 'failed', error: { i18nKey: 'import.upload_ended' } })
  })

  it('sends the other files, then lets the user decide about unreadable ones', async () => {
    // EN: Browsers report an unreadable file in the body like a lost connection.
    // JA: 本文のファイルを読めない場合も、ブラウザは通信断と同じエラーを返す。
    fetchMock().mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/locked': makeFile('locked', '12345', false) }))
    expect(getFolderUpload()).toMatchObject({ phase: 'unsent', unsent: [{ path: 'srv/locked' }], receivedFiles: 1 })
    expect(api.importSkipFiles).not.toHaveBeenCalled()

    await skipUnsentFiles()
    expect(api.importSkipFiles).toHaveBeenCalledWith('s1', [getIdOf('srv/locked')])
    expect(getFolderUpload()).toMatchObject({ phase: 'sent', files: 1 })
  })

  it('opens unreadable files again on request', async () => {
    let locked = true
    const node = { name: 'busy', isDirectory: false, file: (ok: any, fail: any) => (locked ? fail(new Error('busy')) : ok(makeFile('busy', ''))) }
    await chooseFolder({ kind: 'drop', entries: [node as any, entry('ok', makeFile('ok', 'x'))] })
    expect(getFolderUpload()).toMatchObject({ phase: 'unsent', unsent: [{ path: 'busy' }] })
    locked = false
    await retryUnsentFiles()
    expect(getFolderUpload().phase).toBe('sent')
  })

  it('keeps the session when registering fails, so it can be tried again', async () => {
    api.importRegisterFiles.mockRejectedValueOnce({ response: { data: { detail: { code: 'IMPORT_STORAGE_EXHAUSTED', i18n_key: 'k', params: {} } } } })
    await chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(getFolderUpload()).toMatchObject({ phase: 'failed', session: { id: 's1' }, error: { code: 'IMPORT_STORAGE_EXHAUSTED' } })
    await startFolderUpload()
    expect(getFolderUpload().phase).toBe('sent')
  })
})

function fetchMock() {
  return vi.mocked(fetch) as unknown as ReturnType<typeof vi.fn>
}

function getIdOf(path: string): number {
  return [...server.files].find(([, file]) => file.path === path)![0]
}

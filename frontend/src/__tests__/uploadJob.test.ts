// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests of the upload outside React: counting, grouping into requests, retries, pausing, and unreadable files.
 * JA: React の外で動くアップロードのテスト。集計・リクエストへの分割・再試行・一時停止・読めないファイルを扱う。
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { api, server } = vi.hoisted(() => ({
  api: {
    importCreateSession: vi.fn(),
    importRegisterFiles: vi.fn(),
    importSkipFiles: vi.fn(),
    importCancel: vi.fn(),
  },
  server: { differing: false, files: new Map<number, { path: string; size: number; received: number; skipped?: boolean }>() },
}))

vi.mock('@/lib/api', () => ({
  serverApi: api,
  getApiBase: () => '',
  buildCsrfHeaders: (_method: string, extra: Record<string, string>) => extra,
}))
vi.mock('@/lib/logger', () => ({ logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn() } }))

import { BatchQueue, MAX_BATCH_FILES } from '@/lib/upload/batchQueue'
import { buildBatchBody } from '@/lib/upload/batchSender'
import { MAX_UPLOAD_CONNECTIONS, takeConnection } from '@/lib/upload/connections'
import { importUpload } from '@/lib/upload/importUpload'
import { countFiles, type SourceFiles, type UploadSource } from '@/lib/upload/sourceFiles'
import { isLargeUpload, LARGE_UPLOAD_BYTES, LARGE_UPLOAD_FILES } from '@/lib/upload/uploadJob'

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
    getFile: (path: string, _: any, ok: any, fail: any) => (node[path] === undefined || path.includes('?') ? fail(new Error('missing')) : ok(entry(path, node[path]))),
    createReader: () => {
      const children = Object.entries(node).map(([key, value]) => entry(key, value))
      return { readEntries: (ok: any) => ok(children.splice(0, 100)) }
    },
  }
}

function handle(name: string, node: Tree | File): any {
  if (node instanceof File) return { kind: 'file', name, getFile: async () => node }
  return {
    kind: 'directory', name,
    values: async function* () { for (const [key, value] of Object.entries(node)) yield handle(key, value as Tree) },
    getFileHandle: async (key: string) => handle(key, node[key] as File),
  }
}

const pick = (files: Record<string, File>): UploadSource => ({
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

async function acceptBatch(url: string, body: Blob): Promise<Response> {
  if (url.includes('/compare')) return Response.json({ differing: server.differing ? [...server.files.keys()] : [], ...totals() })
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

const flush = async (until: () => boolean) => { await vi.waitFor(() => { if (!until()) throw new Error(importUpload.getState().phase) }, { timeout: 3000 }) }

beforeEach(() => {
  server.files.clear()
  server.differing = false
  api.importCancel.mockResolvedValue({})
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
  vi.stubGlobal('fetch', vi.fn((url: string, init: any) => acceptBatch(url, init.body)))
})

afterEach(() => {
  importUpload.reset()
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('countFiles', () => {
  const never = new AbortController().signal
  const paths = (files: SourceFiles) => Array.from({ length: files.count }, (_, index) => files.path(index))

  it('reads every way of choosing a folder the same way, and opens files again when they are sent', async () => {
    const many = Object.fromEntries(Array.from({ length: 250 }, (_, i) => [`r.${i}.mca`, makeFile(`r.${i}.mca`, 'x')]))
    const tree: Tree = { 'server.properties': makeFile('server.properties', 'a=1'), 'odd?.txt': makeFile('odd?.txt', 'odd'), world: { region: many, none: {} } }
    for (const source of [{ kind: 'drop', entries: [entry('srv', tree)] }, { kind: 'handle', handle: handle('srv', tree) }] as UploadSource[]) {
      const files = await countFiles(source, () => undefined, never)
      expect(files).toMatchObject({ name: 'srv', count: 252, bytes: 256, emptyDirs: ['srv/world/none'] })
      expect(paths(files)).toContain('srv/world/region/r.249.mca')
      expect(await (await files.open(paths(files).indexOf('srv/server.properties')))!.text()).toBe('a=1')
      expect(await (await files.open(paths(files).indexOf('srv/odd?.txt')))!.text()).toBe('odd')
    }
    const picked = await countFiles(pick({ 'srv/a.txt': makeFile('a.txt', 'abc') }), () => undefined, never)
    expect(picked).toMatchObject({ name: 'srv', bytes: 3, count: 1 })
    expect(paths(picked)).toEqual(['srv/a.txt'])
  })

  it('takes several files without a folder', async () => {
    const entries = ['a.txt', 'b.txt'].map((name) => entry(name, makeFile(name, name)))
    const files = await countFiles({ kind: 'drop', entries }, () => undefined, never)
    expect(files.name).toBe('')
    expect(paths(files)).toEqual(['a.txt', 'b.txt'])
    expect(await (await files.open(1))!.text()).toBe('b.txt')
  })

  it('keeps files and folders that cannot be opened instead of losing them', async () => {
    const locked = { ...entry('locked', {}), createReader: () => ({ readEntries: (_: any, fail: any) => fail(new Error('denied')) }) }
    const files = await countFiles({ kind: 'drop', entries: [entry('srv', { 'busy.db': null }), locked] }, () => undefined, never)
    expect(paths(files).sort()).toEqual(['locked', 'srv/busy.db'])
    expect([files.readable(0), files.readable(1)]).toEqual([false, false])
  })

  it('does not send a file that changed after it was counted', async () => {
    const tree: Tree = { 'a.txt': makeFile('a.txt', 'old') }
    const files = await countFiles({ kind: 'drop', entries: [entry('srv', tree)] }, () => undefined, never)
    tree['a.txt'] = makeFile('a.txt', 'longer')
    expect(await files.open(0)).toBeNull()
    await files.recount(0)
    expect(files.bytes).toBe(6)
    expect(await (await files.open(0))!.text()).toBe('longer')
  })

  it('stops when it is cancelled', async () => {
    const abort = new AbortController()
    abort.abort()
    await expect(countFiles({ kind: 'drop', entries: [entry('srv', {})] }, () => undefined, abort.signal)).rejects.toThrow()
  })
})

describe('BatchQueue', () => {
  const queueOf = (sizes: number[], maxBytes: number) => new BatchQueue(sizes.map((_, index) => index), (index) => sizes[index], new Map(), maxBytes)

  it('groups small files and sends one part of a large file at a time', () => {
    const queue = queueOf([4, 4, 4, 25], 10)
    const large = queue.next()!
    expect(large).toEqual([{ index: 3, offset: 0, length: 10 }])
    const small = queue.next()!
    expect(small.map(({ index }) => index)).toEqual([0, 1])
    expect(queue.next()!.map(({ index }) => index)).toEqual([2])
    expect(queue.next()).toBeNull()
    queue.settle(large, true)
    expect(queue.next()).toMatchObject([{ offset: 10, length: 10 }])
    queue.settle(small, false)
    expect(queue.next()!.map(({ index }) => index)).toEqual([0, 1])
    expect(queue.finished).toBe(false)
  })

  it('limits the number of files, includes empty files, and changes the size on request', () => {
    const queue = queueOf(Array(MAX_BATCH_FILES + 1).fill(0), 10)
    expect(queue.next()).toHaveLength(MAX_BATCH_FILES)
    expect(queue.next()).toHaveLength(1)
    const resized = queueOf([10], 10)
    resized.resize(5)
    expect(resized.next()).toMatchObject([{ offset: 0, length: 5 }])
  })

  it('describes the parts in front of the data', async () => {
    const body = buildBatchBody([{ id: 7, offset: 1, length: 3, file: makeFile('f', 'xxxxx') }])
    const text = await new Response(body.slice(4)).text()
    expect(text).toBe('[[7,1,3]]xxx')
  })
})

describe('folder upload', () => {
  it('starts small folders at once and asks before large ones', async () => {
    expect(isLargeUpload(LARGE_UPLOAD_FILES, LARGE_UPLOAD_BYTES)).toBe(false)
    expect(isLargeUpload(LARGE_UPLOAD_FILES + 1, 0)).toBe(true)
    expect(isLargeUpload(1, LARGE_UPLOAD_BYTES + 1)).toBe(true)

    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/big': makeFile('big', 'x'.repeat(33)), 'srv/empty': makeFile('empty', '') }))
    expect(importUpload.getState()).toMatchObject({ phase: 'sent', files: 3, receivedFiles: 3, receivedBytes: 38 })
    expect([...server.files.values()].every((file) => file.received === file.size)).toBe(true)

    importUpload.reset()
    fetchMock().mockClear()
    const huge = Object.defineProperty(makeFile('huge', 'x'), 'size', { value: LARGE_UPLOAD_BYTES + 1 })
    await importUpload.chooseFolder(pick({ 'srv/huge': huge }))
    expect(importUpload.getState().phase).toBe('confirm')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('sends only the rest when a session is continued', async () => {
    server.files.set(1, { path: 'srv/a', size: 5, received: 5 })
    server.files.set(2, { path: 'srv/b', size: 30, received: 20 })
    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/b': makeFile('b', 'x'.repeat(30)) }), { id: 'old' })
    expect(api.importCreateSession).not.toHaveBeenCalled()
    expect(fetchMock().mock.calls.map(([url]) => url)).toEqual(['/api/v1/import/sessions/old/compare?discard=true', '/api/v1/import/sessions/old/batch'])
    expect(importUpload.getState().phase).toBe('sent')
  })

  it('retries after a lost connection without giving up the files', async () => {
    fetchMock().mockRejectedValueOnce(new TypeError('Failed to fetch')).mockResolvedValueOnce(new Response('Internal Server Error', { status: 500 }))
    const upload = importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    await flush(() => importUpload.getState().waiting)
    importUpload.retryConnectionNow()
    await flush(() => fetchMock().mock.calls.length === 2)
    await flush(() => { importUpload.retryConnectionNow(); return importUpload.getState().phase === 'sent' })
    await upload
    expect(importUpload.getState().waiting).toBe(false)
  })

  it('continues as soon as the server is reported to be back', async () => {
    fetchMock().mockRejectedValueOnce(new TypeError('Failed to fetch'))
    const upload = importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    await flush(() => importUpload.getState().waiting)
    const startedAt = Date.now()
    window.dispatchEvent(new Event('sectortail:server-recovered'))
    await upload
    expect(Date.now() - startedAt).toBeLessThan(500)
    expect(importUpload.getState().phase).toBe('sent')
  })

  it('fits the request size to the connection and to proxies with a low limit', async () => {
    const MiB = 1024 * 1024
    const sizes: number[] = []
    const size = 12 * MiB
    const source = () => pick({ 'srv/big': makeFile('big', 'x'.repeat(size)) })
    const run = async (respond: (bytes: number) => Response | null) => {
      sizes.length = 0
      server.files.clear()
      importUpload.reset()
      fetchMock().mockImplementation(async (url: string, init: any) => {
        sizes.push(init.body.size)
        return respond(init.body.size) ?? acceptBatch(url, init.body)
      })
      await importUpload.chooseFolder(source())
      expect(importUpload.getState().phase).toBe('sent')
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
    const upload = importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    await flush(() => fetchMock().mock.calls.length === 1)
    importUpload.pause()
    await upload
    expect(importUpload.getState()).toMatchObject({ phase: 'paused', pausedBy: 'paused' })
    await importUpload.resume()
    expect(importUpload.getState().phase).toBe('sent')
  })

  it.each([
    [401, undefined, 'signed_out'],
    [507, 'IMPORT_STORAGE_EXHAUSTED', 'storage'],
    [413, undefined, 'too_large'],
    [409, 'IMPORT_SOURCE_CHANGED', 'changed'],
  ])('stops with a reason the user can act on (%s)', async (status, code, pausedBy) => {
    fetchMock().mockImplementation(async () => Response.json({ detail: { code } }, { status }))
    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(importUpload.getState()).toMatchObject({ phase: 'paused', pausedBy })
    fetchMock().mockImplementation((url: string, init: any) => acceptBatch(url, init.body))
    await importUpload.resume()
    expect(importUpload.getState().phase).toBe('sent')
  })

  it('reports a session that was cancelled elsewhere', async () => {
    fetchMock().mockImplementation(async () => Response.json({ detail: { code: 'IMPORT_INVALID_STATE' } }, { status: 409 }))
    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(importUpload.getState()).toMatchObject({ phase: 'failed', error: { i18nKey: 'import.upload_ended' } })
  })

  it('sends the other files, then lets the user decide about unreadable ones', async () => {
    // EN: Browsers report an unreadable file in the body like a lost connection.
    // JA: 本文のファイルを読めない場合も、ブラウザは通信断と同じエラーを返す。
    fetchMock().mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello'), 'srv/locked': makeFile('locked', '12345', false) }))
    expect(importUpload.getState()).toMatchObject({ phase: 'unsent', unsent: ['srv/locked'], receivedFiles: 1 })
    expect(api.importSkipFiles).not.toHaveBeenCalled()

    await importUpload.skipUnsent()
    expect(api.importSkipFiles).toHaveBeenCalledWith('s1', [getIdOf('srv/locked')])
    expect(importUpload.getState()).toMatchObject({ phase: 'sent', files: 1 })
  })

  it('opens unreadable files again on request', async () => {
    let locked = true
    const node = { name: 'busy', isDirectory: false, file: (ok: any, fail: any) => (locked ? fail(new Error('busy')) : ok(makeFile('busy', ''))) }
    await importUpload.chooseFolder({ kind: 'drop', entries: [node as any, entry('ok', makeFile('ok', 'x'))] })
    expect(importUpload.getState()).toMatchObject({ phase: 'unsent', unsent: ['busy'] })
    locked = false
    await importUpload.retryUnsent()
    expect(importUpload.getState().phase).toBe('sent')
  })

  it('keeps the session when registering fails, so it can be tried again', async () => {
    api.importRegisterFiles.mockRejectedValueOnce({ response: { data: { detail: { code: 'IMPORT_STORAGE_EXHAUSTED', i18n_key: 'k', params: {} } } } })
    await importUpload.chooseFolder(pick({ 'srv/a': makeFile('a', 'hello') }))
    expect(importUpload.getState()).toMatchObject({ phase: 'failed', session: { id: 's1' }, error: { code: 'IMPORT_STORAGE_EXHAUSTED' } })
    await importUpload.start()
    expect(importUpload.getState().phase).toBe('sent')
  })
})

describe('archive upload', () => {
  const zip = () => makeFile('srv.zip', 'x'.repeat(30))
  const half = () => server.files.set(1, { path: 'srv.zip', size: 30, received: 20 })

  it('uses the same transfer as a folder', async () => {
    await importUpload.chooseArchive(zip())
    expect(api.importCreateSession).toHaveBeenCalledWith({ import_type: 'archive', file_name: 'srv.zip', total_bytes: 30 })
    expect(importUpload.getState()).toMatchObject({ kind: 'archive', phase: 'sent', receivedBytes: 30, sourceName: 'srv.zip' })
  })

  it('continues the same archive, and does not touch what was sent when another one is chosen', async () => {
    half()
    await importUpload.chooseArchive(zip(), { id: 'old' })
    expect(importUpload.getState().phase).toBe('sent')

    half()
    server.differing = true
    fetchMock().mockClear()
    await importUpload.chooseArchive(zip(), { id: 'old' })
    expect(importUpload.getState().phase).toBe('different')
    expect(fetchMock().mock.calls.map(([url]) => url)).toEqual(['/api/v1/import/sessions/old/compare?discard=false'])

    api.importRegisterFiles.mockRejectedValueOnce({ response: { data: { detail: { code: 'IMPORT_SOURCE_CHANGED', i18n_key: 'k', params: {} } } } })
    await importUpload.chooseArchive(zip(), { id: 'old' })
    expect(importUpload.getState()).toMatchObject({ phase: 'different', session: { id: 'old' }, error: null })
    expect(api.importCancel).not.toHaveBeenCalled()

    server.files.clear()
    await importUpload.sendAsNew()
    expect(api.importCancel).toHaveBeenCalledWith('old')
    expect(importUpload.getState()).toMatchObject({ phase: 'sent', session: { id: 's1' } })
  })
})

it('lets uploads take turns with a limited number of connections', async () => {
  const taken = await Promise.all(Array.from({ length: MAX_UPLOAD_CONNECTIONS }, () => takeConnection()))
  let turn = false
  const waiting = takeConnection().then((giveBack) => { turn = true; return giveBack })
  await Promise.resolve()
  expect(turn).toBe(false)
  taken[0]()
  taken[0]()
  ;(await waiting)()
  taken.slice(1).forEach((giveBack) => giveBack())
  const again = await Promise.all(Array.from({ length: MAX_UPLOAD_CONNECTIONS }, () => takeConnection()))
  again.forEach((giveBack) => giveBack())
})

function fetchMock() {
  return vi.mocked(fetch) as unknown as ReturnType<typeof vi.fn>
}

function getIdOf(path: string): number {
  return [...server.files].find(([, file]) => file.path === path)![0]
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests of the file manager's uploads: choosing several files, one question for files of the same name, and
 *     waiting for the server at the end.
 * JA: ファイルマネージャーのアップロードのテスト。複数ファイルの選択、同じ名前のファイルについての 1 回の質問、
 *     最後にサーバーを待つところを扱う。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const { api } = vi.hoisted(() => ({
  api: {
    createUpload: vi.fn(), registerUpload: vi.fn(), answerUpload: vi.fn(), placeUpload: vi.fn(), getUpload: vi.fn(),
    cancelUpload: vi.fn(), skipUpload: vi.fn(), listUploads: vi.fn(),
  },
}))
vi.mock('@/lib/api', () => ({ fileApi: api, serverApi: {}, getApiBase: () => '', buildCsrfHeaders: (_: string, extra: object) => extra }))
vi.mock('@/lib/logger', () => ({ logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn() } }))
const t = (key: string, params?: Record<string, unknown>) => (params ? `${key} ${Object.values(params).join(' ')}` : key)
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t }) }))
vi.mock('@/contexts/SettingsContext', () => ({ useAppSettings: () => ({ formatDateTZ: (iso: string) => iso }) }))

import FileList from '@/components/files/FileList'
import FileToolbar from '@/components/files/FileToolbar'
import FileUploadList from '@/components/files/uploads/FileUploadList'
import { fileUploads, type ServerUpload } from '@/lib/upload/fileUploads'
import type { UploadSource } from '@/lib/upload/sourceFiles'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const serverUpload = (patch: Partial<ServerUpload> = {}): ServerUpload => ({
  id: 'u1', status: 'uploading', server_id: 'srv', path: 'plugins', total_files: 2, total_bytes: 4, received_files: 0, received_bytes: 0,
  attention: null, can_stop: true, result: null, kept: null, storage: { free_bytes: 1 }, ...patch,
})
const done = serverUpload({ status: 'completed', result: { files: 2, bytes: 4, replaced: 0, left_out: 0 } })
const totals = (complete: boolean) => ({ received_files: complete ? 2 : 0, received_bytes: complete ? 4 : 0, total_files: 2, total_bytes: 4, upload_complete: complete })
const listed = (patch: object = {}) => ({
  data: { files: [[11, 0], [12, 0]], limits: { chunk_size_bytes: 100, folder_parallel: 3 }, review: null, left_out: [], upload: serverUpload(), ...totals(false), ...patch },
})
const source = (): UploadSource => ({ kind: 'picker', files: ['a', 'b'].map((name) => new File(['xx'], name, { lastModified: 1000 })) })
const sentIds = async () => Promise.all(vi.mocked(fetch).mock.calls.map(async ([, init]) => {
  const text = await new Response((init as any).body.slice(4)).text()
  return JSON.parse(text.slice(0, text.indexOf(']]') + 2)).map((part: number[]) => part[0])
}))

let host: HTMLDivElement
let root: Root
beforeEach(() => {
  api.createUpload.mockResolvedValue({ data: serverUpload() })
  api.registerUpload.mockResolvedValue(listed())
  api.getUpload.mockResolvedValue({ data: done })
  api.cancelUpload.mockResolvedValue({})
  api.listUploads.mockResolvedValue({ data: { items: [] } })
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ failed: [], ...totals(true) })))
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
  fileUploads.into('srv').forEach((upload) => { upload.reset(); fileUploads.forget(upload) })
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

const current = () => fileUploads.into('srv')[0]
const button = (text: string) => Array.from(host.querySelectorAll<HTMLButtonElement>('button')).find((el) => el.textContent?.includes(text))!
const press = (text: string) => act(async () => { button(text).click(); await new Promise((resolve) => setTimeout(resolve, 20)) })

describe('choosing files', () => {
  const toolbar = (onUpload: (chosen: UploadSource) => void) => act(async () => root.render(
    <FileToolbar viewMode="table" onViewModeChange={() => {}} sortKey="name" onSort={() => {}} onNewFile={() => {}} onNewFolder={() => {}} onUpload={onUpload}
      onRefresh={() => {}} loading={false} clipboard={null} onPaste={() => {}} searchQuery="" onSearchQueryChange={() => {}} onSearchSubmit={() => {}} canWrite t={t} />,
  ))

  it('hands over every chosen file, although clearing the input empties its own list', async () => {
    const onUpload = vi.fn()
    await toolbar(onUpload)
    const input = host.querySelector<HTMLInputElement>('input[type="file"]')!
    const live = [new File(['1'], 'a'), new File(['2'], 'b'), new File(['3'], 'c')]
    Object.defineProperty(input, 'files', { get: () => live })
    Object.defineProperty(input, 'value', { set: () => { live.length = 0 } })
    await act(async () => { input.dispatchEvent(new Event('change', { bubbles: true })) })
    expect(onUpload.mock.calls[0][0].files.map((file: File) => file.name)).toEqual(['a', 'b', 'c'])
  })

  it('shows sending files and sending a folder side by side', async () => {
    const onUpload = vi.fn()
    await toolbar(onUpload)
    expect(button('files.upload')).toBeTruthy()
    const handle = { kind: 'directory', name: 'mods' }
    vi.stubGlobal('showDirectoryPicker', async () => handle)
    await press('files.upload_folder')
    expect(onUpload).toHaveBeenCalledWith({ kind: 'handle', handle })
  })
})

describe('FileUpload', () => {
  it('sends without a question when no name is taken, and waits until the files are in place', async () => {
    api.getUpload.mockResolvedValueOnce({ data: serverUpload({ status: 'processing' }) })
    const phases = new Set<string>()
    const stopWatching = fileUploads.subscribe(() => phases.add(current()?.getState().phase))
    await fileUploads.start('srv', 'Alpha', 'plugins', source())
    expect(api.createUpload).toHaveBeenCalledWith('srv', { path: 'plugins', total_files: 2, total_bytes: 4 })
    expect(await sentIds()).toEqual([[11, 12]])
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe('/api/files/srv/uploads/u1/batch')
    expect(current().getState().phase).toBe('placing')
    // EN: Looking finished too early would hide the upload while the server is still placing the files.
    // JA: 完了したように見えるのが早すぎると、サーバーがまだ配置している間に表示が消えてしまう。
    expect(phases.has('sent')).toBe(false)
    stopWatching()
    await vi.waitFor(() => expect(current().getState().phase).toBe('sent'), { timeout: 2000 })
  })

  it('asks once about files of the same name, and leaves out what the server does not need', async () => {
    const review = { conflicts: 1, conflict_names: ['a'], blocked: 1, blocked_names: [['run.sh', 'launch']] }
    api.registerUpload.mockResolvedValue(listed({ review }))
    api.answerUpload.mockResolvedValue({ data: { left_out: [11], upload: serverUpload(), ...totals(false) } })
    await fileUploads.start('srv', 'Alpha', 'plugins', source())
    expect(current().getState().phase).toBe('question')
    expect(fetch).not.toHaveBeenCalled()

    await act(async () => root.render(<FileUploadList serverId="srv" serverName="Alpha" resuming={null} onResume={() => {}} />))
    expect(host.textContent).toContain('run.shfiles.upload_blocked_launch')
    expect(button('files.upload_go_on').disabled).toBe(true)
    await press('files.upload_policy_skip')
    await press('files.upload_go_on')
    expect(api.answerUpload).toHaveBeenCalledWith('srv', 'u1', 'skip')
    expect(await sentIds()).toEqual([[12]])
  })

  it('asks before replacing worlds of a running server', async () => {
    const attention = { code: 'UPLOAD_SERVER_RUNNING', i18n_key: 'files.upload_server_running', params: { count: 3 } }
    api.getUpload.mockResolvedValue({ data: serverUpload({ status: 'commit_pending', attention }) })
    api.placeUpload.mockResolvedValue({ data: { upload: done } })
    await fileUploads.start('srv', 'Alpha', '', source())
    await vi.waitFor(() => expect(current().getState().phase).toBe('held'))
    await act(async () => root.render(<FileUploadList serverId="srv" serverName="Alpha" resuming={null} onResume={() => {}} />))
    expect(host.textContent).toContain('files.upload_server_running 3')
    await press('files.upload_stop_and_place')
    expect(api.placeUpload).toHaveBeenCalledWith('srv', 'u1', 'stop')
    expect(host.textContent).toContain('files.upload_done 2')
  })

  it('removes what was received when the user stops', async () => {
    api.registerUpload.mockResolvedValue(listed({ review: { conflicts: 1, conflict_names: ['a'], blocked: 0, blocked_names: [] } }))
    await fileUploads.start('srv', 'Alpha', '', source())
    await act(async () => root.render(<FileUploadList serverId="srv" serverName="Alpha" resuming={null} onResume={() => {}} />))
    await press('files.upload_cancel')
    expect(api.cancelUpload).toHaveBeenCalledWith('srv', 'u1')
    expect(fileUploads.into('srv')).toEqual([])
  })

  it('offers unfinished uploads of an earlier tab, and follows those that only wait for the server', async () => {
    const earlier = serverUpload({ id: 'old', status: 'interrupted', received_bytes: 2 })
    api.listUploads.mockResolvedValue({ data: { items: [earlier, serverUpload({ id: 'ready', status: 'processing', received_bytes: 4 })] } })
    const onResume = vi.fn()
    await act(async () => root.render(<FileUploadList serverId="srv" serverName="Alpha" resuming={null} onResume={onResume} />))
    expect(current().getState()).toMatchObject({ phase: 'placing', session: { id: 'ready' } })
    await press('files.upload_continue')
    expect(onResume).toHaveBeenCalledWith(earlier)
    await act(async () => { await fileUploads.start('srv', 'Alpha', 'elsewhere', source(), earlier) })
    expect(api.createUpload).not.toHaveBeenCalled()
    expect(api.registerUpload.mock.calls[0][1]).toBe('old')
    expect(fileUploads.into('srv')[1].path).toBe('plugins')
    fileUploads.into('srv').slice(1).forEach((upload) => { upload.reset(); fileUploads.forget(upload) })
  })

  it('is shown on other screens only while its own file manager is not', async () => {
    api.registerUpload.mockResolvedValue(listed({ review: { conflicts: 1, conflict_names: ['a'], blocked: 0, blocked_names: [] } }))
    await fileUploads.start('srv', 'Alpha', '', source())
    expect(fileUploads.elsewhere()).toHaveLength(1)
    await act(async () => root.render(<FileUploadList serverId="srv" serverName="Alpha" resuming={null} onResume={() => {}} />))
    expect(fileUploads.elsewhere()).toHaveLength(0)
  })
})

it('draws a very long file list step by step, and starts over in another folder', async () => {
  const items = (folder: string) => Array.from({ length: 1200 }, (_, index) => ({ name: `f${index}`, path: `${folder}/f${index}`, is_dir: false, size: 1, modified: 1 }))
  const show = (folder: string) => act(async () => root.render(
    <FileList items={items(folder)} loading={false} emptyText="" viewMode="list" sortKey="name" sortDirection="asc" onSort={() => {}} selectedPaths={new Set()}
      onToggleSelect={() => {}} onSelectAll={() => {}} onClearSelection={() => {}} menuItemsFor={() => []} onContextMenu={() => {}} onOpen={() => {}} formatDate={String} t={t} />,
  ))
  await show('a')
  expect(host.querySelectorAll('li')).toHaveLength(500)
  await press('files.show_more_rows')
  expect(host.querySelectorAll('li')).toHaveLength(1000)
  await show('b')
  expect(host.querySelectorAll('li')).toHaveLength(500)
})

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that server list filters stay out of the way until opened and never hide servers without a visible reason.
 * JA: サーバー一覧の絞り込みが、開くまで表示されず、理由の見えないままサーバーを隠さないことのテスト。
 */
import { act, useEffect } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it } from 'vitest'
import { useServerFilters } from '@/hooks/useServerFilters'
import type { MinecraftServer } from '@/types'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const SERVERS = [
  { id: '1', name: 'alpha', display_name: 'Alpha', status: 'running', server_type: 'paper', mc_version: '1.21', tags: ['friends'] },
  { id: '2', name: 'beta', display_name: 'Beta', status: 'stopped', server_type: 'fabric', mc_version: '1.20', tags: ['test', 'friends'] },
] as unknown as MinecraftServer[]

let root: Root
let filters: ReturnType<typeof useServerFilters>

function Probe({ report }: { report: (value: ReturnType<typeof useServerFilters>) => void }) {
  const value = useServerFilters(SERVERS)
  useEffect(() => report(value))
  return null
}
const mount = async () => {
  root = createRoot(document.body.appendChild(document.createElement('div')))
  await act(async () => root.render(<Probe report={(value) => { filters = value }} />))
}
const run = (change: () => void) => act(async () => change())
const names = () => filters.apply(SERVERS).map((server) => server.name)

beforeEach(async () => {
  window.localStorage.clear()
  await mount()
})
afterEach(async () => {
  await act(async () => root.unmount())
  document.body.innerHTML = ''
})

it('starts closed, showing every server', () => {
  expect(filters.open).toBe(false)
  expect(filters.allTags).toEqual(['friends', 'test'])
  expect(names()).toEqual(['alpha', 'beta'])
})

it('combines search, status, category, and tag', async () => {
  await run(() => filters.update({ search: ' BET ' }))
  expect(names()).toEqual(['beta'])
  await run(() => filters.update({ search: '', status: 'running' }))
  expect(names()).toEqual(['alpha'])
  await run(() => filters.update({ status: '', tag: 'test' }))
  expect(names()).toEqual(['beta'])
  await run(() => filters.update({ search: 'alpha' }))
  expect(names()).toEqual([])
  await run(() => filters.reset())
  expect(filters.active).toBe(false)
})

it('opens when a tag on a card is chosen, and clears the conditions when closed', async () => {
  await run(() => filters.toggleTag('test'))
  expect(filters.open).toBe(true)
  expect(names()).toEqual(['beta'])
  await run(() => filters.toggle(false))
  expect(filters.open).toBe(false)
  expect(names()).toEqual(['alpha', 'beta'])
})

it('stays open next time for people who use it', async () => {
  await run(() => filters.toggle(true))
  await act(async () => root.unmount())
  await mount()
  expect(filters.open).toBe(true)
})

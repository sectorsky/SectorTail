// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that one failed request does not replace the screen while the server is healthy.
 * JA: サーバーが正常な間は、1 件のリクエストの失敗で画面が切り替わらないことを検証するテスト。
 */

import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

const { checkSystemHealth } = vi.hoisted(() => ({ checkSystemHealth: vi.fn() }))
vi.mock('next/navigation', () => ({ usePathname: () => '/servers' }))
vi.mock('@/lib/api', () => ({ checkSystemHealth, getIsSystemRestarting: () => false }))
vi.mock('@/components/SystemStatusScreen', () => ({ default: ({ mode }: { mode: string }) => <p>gate:{mode}</p> }))

import StartupHealthGate from '@/components/StartupHealthGate'

let root: Root
let container: HTMLDivElement

beforeEach(async () => {
  checkSystemHealth.mockResolvedValue({ status: 'ok', ready: true })
  container = document.createElement('div')
  root = createRoot(container)
  await act(async () => { root.render(<StartupHealthGate><input defaultValue="" /></StartupHealthGate>) })
})

afterEach(() => act(() => root.unmount()))

const reportFailure = () => act(async () => {
  window.dispatchEvent(new CustomEvent('sectortail:server-unreachable', { detail: { code: 'ECONNABORTED' } }))
})

it('keeps the screen and its input when the health check succeeds', async () => {
  const input = container.querySelector('input')!
  input.value = 'typed'
  await reportFailure()
  expect(checkSystemHealth).toHaveBeenCalledTimes(2)
  expect(container.querySelector('input')).toBe(input)
  expect(input.value).toBe('typed')
})

it('shows the waiting screen when the health check fails too', async () => {
  checkSystemHealth.mockRejectedValue({ code: 'ERR_NETWORK' })
  await reportFailure()
  expect(container.textContent).toBe('gate:offline')
})

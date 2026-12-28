// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that the waiting screen appears only when the server is really gone, and that the page survives it.
 * JA: 待機画面がサーバーの停止時だけ現れることと、ページの内容が待機画面の後も残ることを検証するテスト。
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

// EN: jsdom has the element but not these methods. JA: jsdom には要素はあるが、これらのメソッドがない。
const showModal = vi.fn()
Object.assign(HTMLDialogElement.prototype, { showModal, close: vi.fn() })

beforeEach(async () => {
  vi.useFakeTimers({ toFake: ['Date'] })
  checkSystemHealth.mockResolvedValue({ status: 'ok', ready: true })
  container = document.createElement('div')
  root = createRoot(container)
  await act(async () => { root.render(<StartupHealthGate><input defaultValue="" /></StartupHealthGate>) })
})

afterEach(async () => {
  await act(async () => root.unmount())
  vi.useRealTimers()
})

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

it('covers the page during an outage and gives it back as it was', async () => {
  vi.setSystemTime(Date.now() + 60_000)
  const input = container.querySelector('input')!
  input.value = 'typed'
  checkSystemHealth.mockRejectedValue({ code: 'ERR_NETWORK' })
  await reportFailure()
  expect(container.querySelector('dialog')?.textContent).toBe('gate:offline')
  expect(showModal).toHaveBeenCalled()
  checkSystemHealth.mockResolvedValue({ status: 'ok', ready: true })
  await reportFailure()
  expect(container.querySelector('dialog')).toBeNull()
  expect(container.querySelector('input')).toBe(input)
  expect(input.value).toBe('typed')
})

it('keeps keys away from the page underneath', async () => {
  const underneath = vi.fn()
  document.body.append(container)
  window.addEventListener('keydown', underneath)
  document.addEventListener('keydown', underneath)
  const press = (target: Element) => target.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
  checkSystemHealth.mockRejectedValue({ code: 'ERR_NETWORK' })
  await reportFailure()
  press(document.body)
  expect(underneath).not.toHaveBeenCalled()
  press(container.querySelector('dialog')!)
  expect(underneath).toHaveBeenCalledTimes(1)
  checkSystemHealth.mockResolvedValue({ status: 'ok', ready: true })
  await reportFailure()
  press(document.body)
  expect(underneath).toHaveBeenCalledTimes(3)
  window.removeEventListener('keydown', underneath)
  document.removeEventListener('keydown', underneath)
  container.remove()
})

it('loads a page again that was opened just before the outage', async () => {
  const input = container.querySelector('input')!
  checkSystemHealth.mockRejectedValue({ code: 'ERR_NETWORK' })
  await reportFailure()
  checkSystemHealth.mockResolvedValue({ status: 'ok', ready: true })
  await reportFailure()
  expect(container.querySelector('input')).not.toBeNull()
  expect(container.querySelector('input')).not.toBe(input)
})

it('shows no page until the server has answered once', async () => {
  checkSystemHealth.mockRejectedValue({ code: 'ERR_NETWORK' })
  await act(async () => root.unmount())
  root = createRoot(container)
  await act(async () => { root.render(<StartupHealthGate><input defaultValue="" /></StartupHealthGate>) })
  expect(container.querySelector('input')).toBeNull()
  expect(container.textContent).toBe('gate:offline')
})

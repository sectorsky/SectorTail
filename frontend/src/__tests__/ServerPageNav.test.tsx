// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests closing the page tiles on phones, and that the state survives a new visit.
 * JA: スマホで画面のタイルを閉じる操作と、その状態が次に開いたときも残ることを検証する。
 */
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import ServerPageNav from '@/components/server/workspace/ServerPageNav'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: (key: string) => key }) }))

const items = [{ key: 'overview', href: '#overview', label: 'Overview' }, { key: 'console', href: '#console', label: 'Console' }]
let host: HTMLDivElement
let root: Root
const mount = () => act(async () => {
  root = createRoot(host)
  root.render(<ServerPageNav items={items} active="overview" label="pages" />)
})
const button = (text: string) => Array.from(host.querySelectorAll('button')).find((el) => el.textContent?.includes(text))
const click = (el: Element | undefined | null) => act(async () => (el as HTMLElement).click())
const shown = () => !host.querySelector('nav')!.closest('[id]')!.className.includes('invisible')

beforeEach(() => {
  window.localStorage.clear()
  host = document.body.appendChild(document.createElement('div'))
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
})

it('shows every page first, and remembers that they were put away', async () => {
  await mount()
  expect(shown()).toBe(true)
  const toggle = button('server_tabs.hide')
  expect(toggle?.getAttribute('aria-expanded')).toBe('true')
  await click(toggle)
  expect(shown()).toBe(false)
  // EN: The same button stays, so the keyboard focus is not lost. JA: 同じボタンのまま変わるため、キーボードの位置を失わない。
  expect(button('server_tabs.show')).toBe(toggle)
  expect(toggle?.getAttribute('aria-expanded')).toBe('false')
  expect(button('server_tabs.show')?.textContent).toContain('Overview')
  await act(async () => root.unmount())
  await mount()
  expect(shown()).toBe(false)
})

it('stays open after it was opened again', async () => {
  window.localStorage.setItem('sector-tail-server-pages-hidden', '1')
  await mount()
  await click(button('server_tabs.show'))
  expect(shown()).toBe(true)
  await click(host.querySelector('a[href="#console"]'))
  expect(shown()).toBe(true)
  expect(window.localStorage.getItem('sector-tail-server-pages-hidden')).toBeNull()
})

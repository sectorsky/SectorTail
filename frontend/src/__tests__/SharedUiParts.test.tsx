// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests for the shared layout parts: advanced sections, action menus, tabs, and mascot fallback.
 * JA: 共通レイアウト部品（くわしい設定、操作メニュー、タブ、キャラクターの代替表示）のテスト。
 */
import React, { act, useState } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ActionMenu from '@/components/ui/ActionMenu'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CastImage from '@/components/ui/CastImage'
import SectionNav from '@/components/ui/SectionNav'
import TabNav from '@/components/ui/TabNav'
import { AuthContext, type AuthUser } from '@/contexts/AuthContext'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { appInfo } from '@/lib/appInfo'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const { savePreferences } = vi.hoisted(() => ({ savePreferences: vi.fn(() => Promise.resolve({ data: {} })) }))
vi.mock('@/lib/api', () => ({ userApi: { updateMyUiPreferences: savePreferences }, authApi: {}, clearAuthCookie: () => {} }))
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: (key: string) => (key === 'ui.list_separator' ? ' / ' : key) }) }))

let host: HTMLDivElement
let root: Root
const render = (node: React.ReactNode) => act(async () => root.render(node))
const click = (element: Element | null | undefined) => act(async () => (element as HTMLElement).click())
const button = (text: string) => Array.from(document.querySelectorAll('button')).find((el) => el.textContent?.includes(text))

function Account({ advancedOpen, children }: { advancedOpen: boolean; children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>({
    ui_preferences: { advanced_open: advancedOpen, dismissed_guides: [], home_seen_at: null, overview_layout: null },
  } as unknown as AuthUser)
  return <AuthContext.Provider value={{ user, setUser } as never}>{children}</AuthContext.Provider>
}

beforeEach(() => {
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(async () => {
  await act(async () => root.unmount())
  host.remove()
  vi.clearAllMocks()
})

describe('AdvancedSection', () => {
  it('names its contents while closed and keeps typed text after closing', async () => {
    await render(
      <Account advancedOpen={false}>
        <AdvancedSection contents={['Java', 'JVM']}>
          <input defaultValue="" />
        </AdvancedSection>
      </Account>,
    )
    const toggle = button('ui.advanced_title')
    expect(toggle?.textContent).toContain('Java / JVM')
    expect(host.querySelector('input')).toBeNull()

    await click(toggle)
    expect(toggle?.getAttribute('aria-expanded')).toBe('true')
    host.querySelector('input')!.value = 'typed'
    await click(toggle)
    expect(host.querySelector('input')!.value).toBe('typed')
    expect(host.querySelector('input')!.closest('[hidden]')).not.toBeNull()
  })

  it('starts open for accounts that prefer it and follows a change of that preference', async () => {
    function Toggle() {
      const { update } = useUiPreferences()
      return <button onClick={() => void update({ advanced_open: false })}>prefer closed</button>
    }
    await render(
      <Account advancedOpen>
        <Toggle />
        <AdvancedSection contents={[]}>
          <p>inside</p>
        </AdvancedSection>
      </Account>,
    )
    const toggle = button('ui.advanced_title')
    expect(toggle?.getAttribute('aria-expanded')).toBe('true')
    await click(button('prefer closed'))
    expect(toggle?.getAttribute('aria-expanded')).toBe('false')
    expect(savePreferences).toHaveBeenCalledWith({ advanced_open: false })
  })
})

describe('ActionMenu', () => {
  it('hides unavailable actions, moves with the arrow keys, and returns focus', async () => {
    const restart = vi.fn()
    const remove = vi.fn()
    await render(
      <ActionMenu
        items={[
          { key: 'restart', label: 'Restart', onSelect: restart },
          { key: 'kill', label: 'Force stop', onSelect: vi.fn(), hidden: true },
          { key: 'map', label: 'Map', href: '/map', disabled: true },
          { key: 'delete', label: 'Delete', onSelect: remove, danger: true },
        ]}
      />,
    )
    const trigger = host.querySelector('button')!
    await click(trigger)
    const menu = document.querySelector('[role="menu"]')!
    expect(menu.textContent).not.toContain('Force stop')
    expect(document.activeElement?.textContent).toBe('Restart')
    await act(async () => menu.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true })))
    expect(document.activeElement?.textContent).toBe('Delete')
    await click(document.activeElement)
    expect(remove).toHaveBeenCalledTimes(1)
    expect(restart).not.toHaveBeenCalled()
    expect(document.querySelector('[role="menu"]')).toBeNull()
    expect(document.activeElement).toBe(trigger)
  })

  it('closes only for a scroll that moves its button', async () => {
    await render(<><div id="around"><ActionMenu items={[{ key: 'a', label: 'A' }]} /></div><input /></>)
    await click(host.querySelector('button'))
    // EN: A text field scrolls back to its start when it loses focus to the menu.
    // JA: 入力欄は、メニューへフォーカスが移ると先頭までスクロールして戻る。
    await act(async () => host.querySelector('input')!.dispatchEvent(new Event('scroll')))
    expect(document.querySelector('[role="menu"]')).not.toBeNull()
    await act(async () => host.querySelector('#around')!.dispatchEvent(new Event('scroll')))
    expect(document.querySelector('[role="menu"]')).toBeNull()
  })

  it('renders nothing when no action is available', async () => {
    await render(<ActionMenu items={[{ key: 'a', label: 'A', hidden: true }]} />)
    expect(host.innerHTML).toBe('')
  })
})

it('TabNav marks only the current page', async () => {
  await render(<TabNav label="tabs" active="b" items={[{ key: 'a', href: '/a', label: 'A' }, { key: 'b', href: '/b', label: 'B', mark: 'unsaved' }]} />)
  expect(Array.from(host.querySelectorAll('[aria-current="page"]')).map((el) => el.getAttribute('href'))).toEqual(['/b'])
  expect(host.querySelector('[aria-current="page"]')?.textContent).toContain('unsaved')
})

it('SectionNav shows every section without having to open anything', async () => {
  const onSelect = vi.fn()
  const items = ['one', 'two', 'three', 'four', 'five'].map((key) => ({ key, label: key, mark: key === 'three' ? 'unsaved' : undefined }))
  await render(<SectionNav fit="medium" label="sections" active="one" items={items} onSelect={onSelect} />)
  const tabs = Array.from(host.querySelectorAll<HTMLButtonElement>('[role="tablist"] [role="tab"]'))
  expect(tabs.map((el) => el.textContent)).toEqual(['one', 'two', 'threeunsaved', 'four', 'five'])
  expect(tabs.map((el) => el.getAttribute('aria-selected'))).toEqual(['true', 'false', 'false', 'false', 'false'])
  await click(tabs[4])
  expect(onSelect).toHaveBeenCalledWith('five')
})

it('SectionNav keeps the full name for assistive technology when a tile shows a shortened one', async () => {
  await render(<SectionNav fit="tiles" label="sections" active="a" items={[{ key: 'a', href: '/a', label: 'Automation', compactLabel: 'Auto\nmation' }, { key: 'b', href: '/b', label: 'B' }]} />)
  const [first] = Array.from(host.querySelectorAll('nav a'))
  expect(first.getAttribute('aria-current')).toBe('page')
  expect(first.querySelector('[aria-hidden="true"]')?.textContent).toBe('Auto\nmation')
  expect(first.querySelector('.sr-only')?.textContent).toBe('Automation')
})

it('CastImage falls back to the logo when the artwork is missing', async () => {
  await render(<CastImage pose="wave" />)
  const image = host.querySelector('img')!
  expect(image.getAttribute('src')).toBe('/images/cast/wave.webp')
  await act(async () => image.dispatchEvent(new Event('error')))
  expect(image.getAttribute('src')).toBe(appInfo.logo)
})

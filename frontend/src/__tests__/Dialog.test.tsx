// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that the shared dialog keeps the keyboard inside, can be left safely, and gives focus back.
 * JA: 共通ダイアログが、キーボード操作を中に保ち、安全に閉じられ、選択位置を元へ戻すことのテスト。
 */
import { act, useState } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'

;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
vi.mock('@/contexts/I18nContext', () => ({ useI18n: () => ({ t: (key: string) => key }) }))
vi.mock('framer-motion', async () => {
  const React = await import('react')
  const plain = React.forwardRef<HTMLDivElement, Record<string, unknown>>(function Plain({ initial, animate, exit, transition, ...props }, ref) {
    void [initial, animate, exit, transition]
    return <div ref={ref} {...props} />
  })
  return { AnimatePresence: ({ children }: { children: React.ReactNode }) => children, motion: { div: plain } }
})

let root: Root
const dialog = () => document.querySelector<HTMLElement>('[role="dialog"]')
const press = (key: string) => act(async () => { document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })) })

function Page({ backdrop }: { backdrop?: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button id="opener" type="button" onClick={() => setOpen(true)}>open</button>
      <Dialog open={open} onClose={() => setOpen(false)} title="Title" closeOnBackdrop={backdrop} footer={<button type="button">Save</button>}>
        <input aria-label="name" />
      </Dialog>
    </>
  )
}

const openPage = async (node: React.ReactNode) => {
  await act(async () => root.render(node))
  const opener = document.getElementById('opener')!
  opener.focus()
  await act(async () => opener.click())
}

beforeEach(() => { root = createRoot(document.body.appendChild(document.createElement('div'))) })
afterEach(async () => {
  await act(async () => root.unmount())
  document.body.innerHTML = ''
})

it('names itself, stops the page behind from scrolling, and returns focus when closed', async () => {
  await openPage(<Page />)
  expect(document.getElementById(dialog()!.getAttribute('aria-labelledby')!)?.textContent).toBe('Title')
  expect(document.activeElement).toBe(dialog())
  expect(document.body.style.overflow).toBe('hidden')
  await press('Escape')
  expect(dialog()).toBeNull()
  expect(document.body.style.overflow).toBe('')
  expect(document.activeElement?.id).toBe('opener')
})

it('keeps input when the area outside is pressed, if asked to', async () => {
  const pressOutside = () => act(async () => { dialog()!.parentElement!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true })) })
  await openPage(<Page backdrop={false} />)
  await pressOutside()
  expect(dialog()).not.toBeNull()
  await press('Escape')
  await openPage(<Page />)
  await pressOutside()
  expect(dialog()).toBeNull()
})

it('shows a choice as a radio button only when it stays on the screen', async () => {
  await act(async () => root.render(<><ChoiceCard selected title="stay" onSelect={() => undefined} /><ChoiceCard title="go" onSelect={() => undefined} /></>))
  const [stay, go] = Array.from(document.querySelectorAll('button'))
  expect(stay.getAttribute('role')).toBe('radio')
  expect(stay.getAttribute('aria-checked')).toBe('true')
  expect(go.hasAttribute('role')).toBe(false)
})

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The same actions as the row menu, opened where the user right-clicked or pressed and held.
 * JA: 行のメニューと同じ操作を、右クリックや長押しした位置に表示する。
 */
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'
import { cn } from '@/lib/utils'

const EDGE = 8

interface Props {
  title: string
  x: number
  y: number
  items: ActionMenuItem[]
  onClose: () => void
}

export default function FileContextMenu({ title, x, y, items, onClose }: Props) {
  const menuRef = useRef<HTMLDivElement>(null)
  const [position, setPosition] = useState<{ top: number; left: number } | null>(null)

  useLayoutEffect(() => {
    const menu = menuRef.current
    if (!menu) return
    // EN: The visual viewport excludes the on-screen keyboard and the browser's address bar.
    // JA: visualViewport は、画面キーボードやアドレスバーを除いた、実際に見えている範囲を返す。
    const view = window.visualViewport
    const width = view?.width ?? window.innerWidth
    const height = view?.height ?? window.innerHeight
    setPosition({
      left: Math.max(EDGE, Math.min(x, width - menu.offsetWidth - EDGE)),
      top: Math.max(EDGE, Math.min(y, height - menu.offsetHeight - EDGE)),
    })
    menu.querySelector<HTMLButtonElement>('[role="menuitem"]')?.focus()
  }, [x, y])

  useEffect(() => {
    const onPointerDown = (event: PointerEvent) => { if (!menuRef.current?.contains(event.target as Node)) onClose() }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
      event.preventDefault()
      const entries = Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? [])
      const step = event.key === 'ArrowDown' ? 1 : -1
      entries[(entries.indexOf(document.activeElement as HTMLButtonElement) + step + entries.length) % entries.length]?.focus()
    }
    const onScroll = (event: Event) => { if (!menuRef.current?.contains(event.target as Node)) onClose() }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    window.addEventListener('resize', onClose)
    window.addEventListener('scroll', onScroll, true)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('resize', onClose)
      window.removeEventListener('scroll', onScroll, true)
    }
  }, [onClose])

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      aria-label={title}
      onContextMenu={(event) => event.preventDefault()}
      style={position ?? { top: 0, left: 0, visibility: 'hidden' }}
      className="card-puffy fixed z-50 max-h-[85dvh] w-64 overflow-y-auto rounded-3xl p-2"
    >
      <p className="break-all px-3 pb-1.5 pt-1 text-sm font-bold text-gray-600 dark:text-gray-300">{title}</p>
      {items.filter((item) => !item.hidden).map(({ key, label, icon: Icon, danger, onSelect }) => (
        <button
          key={key}
          type="button"
          role="menuitem"
          onClick={() => { onClose(); onSelect?.() }}
          className={cn(
            'flex min-h-11 w-full items-center gap-3 rounded-2xl px-3 text-left text-sm font-bold hover:bg-pastel-blue/20 dark:hover:bg-dream-border/50',
            danger ? 'text-red-600 dark:text-red-300' : 'text-gray-700 dark:text-gray-100',
          )}
        >
          {Icon && <Icon size={17} className="shrink-0" />} {label}
        </button>
      ))}
    </div>,
    document.body,
  )
}

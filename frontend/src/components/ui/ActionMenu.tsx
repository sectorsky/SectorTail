'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: "More actions" menu holding everything that is not the main action of a card or page.
 * JA: カードや画面の主な操作以外をまとめる「そのほかの操作」メニュー。
 */
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ComponentType, type KeyboardEvent } from 'react'
import { createPortal } from 'react-dom'
import Link from 'next/link'
import { Check, ChevronDown, MoreHorizontal } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

export interface ActionMenuItem {
  key: string
  label: string
  icon?: ComponentType<{ size?: number; className?: string }>
  onSelect?: () => void
  href?: string
  external?: boolean
  danger?: boolean
  disabled?: boolean
  hidden?: boolean
  /** EN: Turns the entry into an on/off choice. JA: 指定すると、オン・オフを切り替える項目になる。 */
  checked?: boolean
}

interface ActionMenuProps {
  items: ActionMenuItem[]
  label?: string
  /** EN: Shows the label instead of the dots. JA: 「…」の代わりに文字を表示する。 */
  showLabel?: boolean
  className?: string
}

const MENU_WIDTH = 248
const GAP = 8
const ENABLED_ENTRY = '[role^="menuitem"]:not([aria-disabled="true"])'

export default function ActionMenu({ items, label, showLabel = false, className }: ActionMenuProps) {
  const { t } = useI18n()
  const menuId = useId()
  const triggerRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [position, setPosition] = useState<{ top: number; left: number }>({ top: 0, left: 0 })
  const visible = items.filter((item) => !item.hidden)
  const text = label ?? t('ui.more_actions')

  const close = useCallback((restoreFocus: boolean) => {
    setOpen(false)
    if (restoreFocus) triggerRef.current?.focus()
  }, [])

  useLayoutEffect(() => {
    if (!open || !triggerRef.current || !menuRef.current) return
    const anchor = triggerRef.current.getBoundingClientRect()
    const height = menuRef.current.offsetHeight
    const below = anchor.bottom + GAP
    const top = below + height > window.innerHeight - GAP ? Math.max(GAP, anchor.top - GAP - height) : below
    const left = Math.min(Math.max(GAP, anchor.right - MENU_WIDTH), window.innerWidth - MENU_WIDTH - GAP)
    setPosition({ top, left })
    menuRef.current.querySelector<HTMLElement>(ENABLED_ENTRY)?.focus()
  }, [open])

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node
      if (!menuRef.current?.contains(target) && !triggerRef.current?.contains(target)) close(false)
    }
    const onMove = () => close(false)
    // EN: Only a scroll that moves the button leaves the menu in the wrong place. A text field also scrolls by itself
    //     when it loses focus to the menu.
    // JA: メニューの位置がずれるのは、ボタンごと動くスクロールだけ。入力欄も、メニューへフォーカスが移ると自分の中で
    //     スクロールするため、区別する。
    const onScroll = (event: Event) => {
      if ((event.target as Node).contains(triggerRef.current)) close(false)
    }
    document.addEventListener('pointerdown', onPointerDown)
    window.addEventListener('resize', onMove)
    window.addEventListener('scroll', onScroll, true)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('scroll', onScroll, true)
    }
  }, [open, close])

  if (visible.length === 0) return null

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape' || event.key === 'Tab') {
      event.stopPropagation()
      if (event.key === 'Escape') event.preventDefault()
      close(true)
      return
    }
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (!step) return
    event.preventDefault()
    const entries = Array.from(menuRef.current?.querySelectorAll<HTMLElement>(ENABLED_ENTRY) ?? [])
    const index = entries.indexOf(document.activeElement as HTMLElement)
    entries[(index + step + entries.length) % entries.length]?.focus()
  }

  const itemClass = (item: ActionMenuItem) =>
    cn(
      'flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-bold transition-colors',
      item.danger
        ? 'text-red-600 hover:bg-red-50 focus:bg-red-50 dark:text-red-300 dark:hover:bg-red-900/30 dark:focus:bg-red-900/30'
        : 'text-gray-700 hover:bg-pastel-blue/25 focus:bg-pastel-blue/25 dark:text-gray-100 dark:hover:bg-dream-border/50 dark:focus:bg-dream-border/50',
      item.disabled && 'cursor-not-allowed opacity-50',
    )

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={text}
        title={showLabel ? undefined : text}
        onClick={() => setOpen((value) => !value)}
        className={cn('btn-plain inline-flex min-h-11 min-w-11 items-center justify-center gap-2 px-3 text-sm', className)}
      >
        {showLabel ? (
          <>
            <span className="whitespace-nowrap">{text}</span>
            <ChevronDown size={16} aria-hidden="true" />
          </>
        ) : (
          <MoreHorizontal size={20} aria-hidden="true" />
        )}
      </button>
      {open &&
        createPortal(
          <div
            ref={menuRef}
            id={menuId}
            role="menu"
            aria-label={text}
            onKeyDown={onKeyDown}
            style={{ top: position.top, left: position.left, width: MENU_WIDTH }}
            className="card-puffy fixed z-[55] max-h-[70vh] space-y-0.5 overflow-y-auto rounded-2xl p-2"
          >
            {visible.map((item) => {
              const Icon = item.icon
              const body = (
                <>
                  {Icon && <Icon size={17} className="shrink-0" />}
                  <span className="min-w-0 flex-1">{item.label}</span>
                  {item.checked && <Check size={17} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />}
                </>
              )
              if (item.href && !item.disabled) {
                return item.external ? (
                  <a key={item.key} role="menuitem" href={item.href} target="_blank" rel="noopener noreferrer" onClick={() => close(false)} className={itemClass(item)}>
                    {body}
                  </a>
                ) : (
                  <Link key={item.key} role="menuitem" href={item.href} onClick={() => close(false)} className={itemClass(item)}>
                    {body}
                  </Link>
                )
              }
              return (
                <button
                  key={item.key}
                  type="button"
                  role={item.checked === undefined ? 'menuitem' : 'menuitemcheckbox'}
                  aria-checked={item.checked}
                  aria-disabled={item.disabled}
                  onClick={() => {
                    if (item.disabled) return
                    close(true)
                    item.onSelect?.()
                  }}
                  className={itemClass(item)}
                >
                  {body}
                </button>
              )
            })}
          </div>,
          document.body,
        )}
    </>
  )
}

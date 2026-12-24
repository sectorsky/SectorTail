'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Inline "+ Var" trigger button opening a Portal Popover on desktop and Bottom Sheet on mobile for 1-tap placeholder insertion.
 * JA: 各入力欄ラベル横に配置し、PC はポップオーバー／スマホはボトムシートで 1 タップ挿入できる共通「+ 変数」トリガーボタン。
 */

import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Sparkles, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import type { DiscordPlaceholderContext, DiscordPlaceholderDef } from '@/types'

import DiscordPlaceholderPicker from './DiscordPlaceholderPicker'

interface DiscordPlaceholderInsertButtonProps {
  context: DiscordPlaceholderContext
  onInsert: (token: string) => void
  placeholders?: DiscordPlaceholderDef[]
  isUrlField?: boolean
  showCategoryTabs?: boolean
  fieldLabel?: string
  disabled?: boolean
}

interface PopoverPos {
  top: number
  left: number
}

export default function DiscordPlaceholderInsertButton({
  context,
  onInsert,
  placeholders,
  isUrlField = false,
  showCategoryTabs = true,
  fieldLabel,
  disabled = false,
}: DiscordPlaceholderInsertButtonProps) {
  const { t } = useI18n()
  const [open, setOpen] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [isMobile, setIsMobile] = useState(false)
  const [pos, setPos] = useState<PopoverPos>({ top: 0, left: 0 })
  const [positioned, setPositioned] = useState(false)

  const triggerRef = useRef<HTMLButtonElement | null>(null)
  const panelRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    setMounted(true)
  }, [])

  const updateViewport = () => {
    if (typeof window === 'undefined') return
    setIsMobile(window.innerWidth < 640)
  }

  useEffect(() => {
    if (!open) {
      setPositioned(false)
      return
    }
    updateViewport()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        e.stopPropagation()
        setOpen(false)
      }
    }
    const onPointerDown = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node | null
      if (triggerRef.current?.contains(target) || panelRef.current?.contains(target)) return
      setOpen(false)
    }
    const onResize = () => updateViewport()

    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('touchstart', onPointerDown)
    window.addEventListener('resize', onResize)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('touchstart', onPointerDown)
      window.removeEventListener('resize', onResize)
    }
  }, [open])

  useLayoutEffect(() => {
    if (!open || isMobile || !triggerRef.current || !panelRef.current) return
    const margin = 8
    const vw = window.innerWidth
    const vh = window.innerHeight
    const trig = triggerRef.current.getBoundingClientRect()
    const panel = panelRef.current.getBoundingClientRect()

    const spaceBelow = vh - trig.bottom
    const spaceAbove = trig.top
    let top = trig.bottom + margin
    if (spaceBelow < panel.height + margin && spaceAbove > spaceBelow) {
      top = Math.max(margin, trig.top - panel.height - margin)
    }
    top = Math.max(margin, Math.min(top, vh - panel.height - margin))

    let left = trig.right - panel.width
    left = Math.max(margin, Math.min(left, vw - panel.width - margin))

    setPos({ top, left })
    setPositioned(true)
  }, [open, isMobile])

  const handleToggle = () => {
    if (disabled) return
    updateViewport()
    setOpen((prev) => !prev)
  }

  const handleSelectToken = (token: string) => {
    onInsert(token)
    setOpen(false)
  }

  const titleText = fieldLabel
    ? t('discord_ui.insert_var_sheet_title', { field: fieldLabel })
    : t('discord_ui.ph_picker_title')

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-expanded={open}
        onMouseDown={(e) => e.preventDefault()}
        onClick={handleToggle}
        className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-pastel-pink/50 bg-pastel-pink/15 min-h-9 px-3 py-1 text-sm font-bold text-gray-700 transition hover:bg-pastel-pink/30 disabled:cursor-not-allowed disabled:opacity-45 dark:border-dream-neon-pink/40 dark:bg-dream-neon-pink/15 dark:text-dream-neon-pink dark:hover:bg-dream-neon-pink/25"
      >
        <Sparkles size={16} />
        <span>{t('discord_ui.insert_var_btn')}</span>
      </button>

      {open &&
        mounted &&
        createPortal(
          isMobile ? (
            <div
              className="fixed inset-0 z-[80] flex items-end bg-black/40 backdrop-blur-sm"
              onClick={(e) => {
                if (e.target === e.currentTarget) setOpen(false)
              }}
            >
              <div
                ref={panelRef}
                role="dialog"
                aria-modal="true"
                aria-label={titleText}
                className="flex max-h-[82vh] w-full flex-col gap-2.5 rounded-t-3xl border-t border-pastel-blue/40 bg-white p-3.5 shadow-2xl dark:border-dream-border dark:bg-dream-surface"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-extrabold text-gray-800 dark:text-white">
                    {titleText}
                  </span>
                  <button
                    type="button"
                    onClick={() => setOpen(false)}
                    aria-label={t('common.close')}
                    className="rounded-xl p-1.5 text-gray-500 hover:bg-pastel-blue/15 dark:text-gray-300"
                  >
                    <X size={16} />
                  </button>
                </div>
                <div className="min-h-0 flex-1 overflow-y-auto">
                  <DiscordPlaceholderPicker
                    context={context}
                    placeholders={placeholders}
                    defaultUrlOnly={isUrlField}
                    showCategoryTabs={showCategoryTabs}
                    compact={true}
                    onInsert={handleSelectToken}
                  />
                </div>
              </div>
            </div>
          ) : (
            <div
              ref={panelRef}
              role="dialog"
              aria-label={titleText}
              style={{
                position: 'fixed',
                top: pos.top,
                left: pos.left,
                width: 'min(92vw, 420px)',
                visibility: positioned ? 'visible' : 'hidden',
              }}
              className="card-puffy z-[80] space-y-2 border border-pastel-blue/40 p-3 shadow-2xl dark:border-dream-border"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-sm font-extrabold text-gray-700 dark:text-gray-100">
                  {titleText}
                </span>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label={t('common.close')}
                  className="rounded-lg p-1 text-gray-400 hover:bg-pastel-blue/15 dark:text-gray-300"
                >
                  <X size={16} />
                </button>
              </div>
              <DiscordPlaceholderPicker
                context={context}
                placeholders={placeholders}
                defaultUrlOnly={isUrlField}
                showCategoryTabs={showCategoryTabs}
                compact={true}
                onInsert={handleSelectToken}
              />
            </div>
          ),
          document.body,
        )}
    </>
  )
}

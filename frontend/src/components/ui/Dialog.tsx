'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared dialog. It keeps the title and the action row in view while the content scrolls, keeps keyboard focus
 *     inside, and slides up from the bottom on phones where the thumb can reach the buttons.
 * JA: 共通のダイアログ。中身だけがスクロールし、題名と操作ボタンは常に見える。キーボードの選択はダイアログの中に保ち、
 *     スマホでは親指でボタンに届くよう、画面の下から表示する。
 */
import { useContext, useEffect, useId, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { X } from 'lucide-react'
import { OverlayRootContext } from '@/components/ui/overlayRoot'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

const WIDTHS = { sm: 'sm:max-w-md', md: 'sm:max-w-xl', lg: 'sm:max-w-3xl', xl: 'sm:max-w-5xl' } as const
const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

interface DialogProps {
  open: boolean
  onClose: () => void
  title: string
  description?: ReactNode
  /** EN: Shown above the title, such as the step progress. JA: 題名の上に表示する内容。手順の進み具合など。 */
  eyebrow?: ReactNode
  size?: keyof typeof WIDTHS
  footer?: ReactNode
  /** EN: Off for forms, so a stray tap does not discard input. JA: 入力欄がある場合は false にし、誤操作で入力が消えるのを防ぐ。 */
  closeOnBackdrop?: boolean
  /** EN: Fixed height for content that scrolls in its own panes. JA: 中身が区画ごとにスクロールする場合に、高さを固定する。 */
  fill?: boolean
  children: ReactNode
}

export default function Dialog({ open, onClose, title, description, eyebrow, size = 'md', footer, closeOnBackdrop = true, fill = false, children }: DialogProps) {
  const { t } = useI18n()
  const overlayRoot = useContext(OverlayRootContext)
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)
  const closeRef = useRef(onClose)
  useEffect(() => { closeRef.current = onClose }, [onClose])

  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    panelRef.current?.focus()
    const onKeyDown = (event: KeyboardEvent) => {
      const panel = panelRef.current
      // EN: A dialog or menu opened on top handles its own keys. JA: 上に重ねて開いたダイアログやメニューがある間は、そちらに任せる。
      if (!panel || event.defaultPrevented || !(panel.contains(document.activeElement) || document.activeElement === document.body)) return
      if (event.key === 'Escape') {
        event.preventDefault()
        closeRef.current()
        return
      }
      if (event.key !== 'Tab') return
      const items = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => el.offsetParent !== null)
      const first = items[0]
      const last = items[items.length - 1]
      const atStart = document.activeElement === first || document.activeElement === panel
      if (!first || (event.shiftKey ? !atStart : document.activeElement !== last)) return
      event.preventDefault()
      ;(event.shiftKey ? last : first).focus()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = overflow
      previous?.focus?.()
    }
  }, [open])

  if (typeof document === 'undefined') return null

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 backdrop-blur-sm sm:items-center sm:p-4"
          onMouseDown={(event) => { if (closeOnBackdrop && event.target === event.currentTarget) onClose() }}
        >
          <motion.div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            tabIndex={-1}
            initial={{ y: 40, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 40, opacity: 0 }}
            transition={{ type: 'spring', damping: 28, stiffness: 320 }}
            className={cn('card-puffy flex max-h-[92dvh] w-full flex-col rounded-b-none outline-none sm:max-h-[90dvh] sm:rounded-3xl', WIDTHS[size], fill && 'h-[92dvh] sm:h-[90dvh]')}
          >
            <header className="flex items-start gap-3 px-5 pb-1.5 pt-5 sm:px-7 sm:pt-6">
              <div className="min-w-0 flex-1 space-y-1.5">
                {eyebrow}
                <h2 id={titleId} className="text-xl font-extrabold leading-snug text-gray-800 dark:text-white sm:text-2xl">{title}</h2>
                {description && <p className="text-sm text-gray-600 dark:text-gray-300">{description}</p>}
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label={t('common.close')}
                className="-mr-2 inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl text-gray-500 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-border/50"
              >
                <X size={21} aria-hidden="true" />
              </button>
            </header>
            {/* EN: The scrolling area cuts off whatever is drawn outside it. The top padding leaves room for the edge, the
                hover movement, and the focus frame of a button placed first.
                JA: スクロール領域の外にはみ出した部分は表示されない。先頭に置いたボタンの縁・ホバー時の動き・フォーカス枠が
                切れないよう、上に余白を設ける。 */}
            <div className={cn('min-h-0 flex-1 px-5 pb-5 pt-1.5 sm:px-7', fill ? 'flex flex-col overflow-hidden' : 'custom-scrollbar overflow-y-auto overscroll-contain')}>{children}</div>
            {footer && (
              <footer className="flex flex-wrap items-center gap-3 border-t border-pastel-blue/30 px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-4 dark:border-dream-border sm:px-7 sm:pb-5">{footer}</footer>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    overlayRoot ?? document.body,
  )
}

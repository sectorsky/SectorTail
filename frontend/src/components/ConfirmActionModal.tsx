'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Reusable confirmation modal with optional reason text input and tone variants.
 * JA: 任意の理由入力欄および警告トーン切り替えを備えた再利用可能な確認モーダル。
 */

import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, AlertTriangle, HelpCircle, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'

/**
 * EN: Optional text input configuration rendered inside ConfirmActionModal.
 * JA: ConfirmActionModal 内に描画する任意テキスト入力欄の設定。
 */
export interface ConfirmModalInputConfig {
  label: string
  placeholder?: string
  initialValue?: string
  required?: boolean
  maxLength?: number
}

/**
 * EN: Props for ConfirmActionModal component.
 * JA: ConfirmActionModal コンポーネントのプロパティ定義。
 */
export interface ConfirmActionModalProps {
  open: boolean
  title: string
  description: string
  details?: string[]
  confirmLabel: string
  cancelLabel?: string
  tone?: 'danger' | 'warning' | 'info'
  loading?: boolean
  zIndexClass?: string
  inputConfig?: ConfirmModalInputConfig
  onConfirm: (inputValue?: string) => void | Promise<void>
  onCancel: () => void
}

const TONE_STYLES = {
  danger: {
    iconWrap:
      'bg-red-100/90 text-red-600 dark:bg-red-900/40 dark:text-red-300 border border-red-200/70 dark:border-red-700/40',
    buttonClass: 'btn-puffy-danger',
  },
  warning: {
    iconWrap:
      'bg-amber-100/90 text-amber-600 dark:bg-amber-900/40 dark:text-amber-300 border border-amber-200/70 dark:border-amber-700/40',
    buttonClass: 'btn-puffy-violet',
  },
  info: {
    iconWrap:
      'bg-pastel-blue/30 text-blue-600 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue border border-pastel-blue/50 dark:border-dream-border',
    buttonClass: 'btn-puffy',
  },
} as const

/**
 * EN: Render a soft spring-animated confirmation dialog before executing destructive or risky operations.
 * JA: 破壊的または影響の大きい操作の実行前にスプリングアニメーション付きの確認ダイアログを表示する。
 */
export default function ConfirmActionModal({
  open,
  title,
  description,
  details,
  confirmLabel,
  cancelLabel,
  tone = 'warning',
  loading = false,
  zIndexClass = 'z-50',
  inputConfig,
  onConfirm,
  onCancel,
}: ConfirmActionModalProps) {
  const { t } = useI18n()
  const [inputValue, setInputValue] = useState(inputConfig?.initialValue ?? '')
  const panelRef = useRef<HTMLDivElement>(null)

  // EN: Taking the focus keeps a dialog underneath from reacting to the same key, such as Escape.
  // JA: 選択位置を受け取ることで、下に開いているダイアログが Escape などの同じキーに反応するのを防ぐ。
  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    if (!panelRef.current?.contains(previous)) panelRef.current?.focus()
    return () => previous?.focus?.()
  }, [open])

  useEffect(() => {
    if (open) {
      setInputValue(inputConfig?.initialValue ?? '')
    }
  }, [open, inputConfig?.initialValue])

  useEffect(() => {
    if (!open) return
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !loading) {
        onCancel()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, loading, onCancel])

  const style = TONE_STYLES[tone]
  const ToneIcon = tone === 'danger' ? AlertTriangle : tone === 'warning' ? AlertCircle : HelpCircle
  const isInputMissing = Boolean(inputConfig?.required && !inputValue.trim())

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (loading || isInputMissing) return
    onConfirm(inputConfig ? inputValue : undefined)
  }

  return (
    <AnimatePresence>
      {open && (
        <div
          className={`fixed inset-0 ${zIndexClass} flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm`}
          onClick={() => {
            if (!loading) onCancel()
          }}
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-action-modal-title"
        >
          <motion.div
            ref={panelRef}
            tabIndex={-1}
            initial={{ opacity: 0, scale: 0.9, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-md space-y-4 p-6 outline-none"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <div className={`w-10 h-10 rounded-2xl flex items-center justify-center shrink-0 ${style.iconWrap}`}>
                  <ToneIcon size={20} />
                </div>
                <h3
                  id="confirm-action-modal-title"
                  className="break-words text-lg font-black leading-snug text-gray-800 dark:text-white"
                >
                  {title}
                </h3>
              </div>
              <button
                type="button"
                onClick={onCancel}
                disabled={loading}
                aria-label={t('common.cancel')}
                className="-mr-2 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-gray-500 hover:bg-pastel-blue/20 disabled:opacity-50 dark:text-gray-300 dark:hover:bg-dream-border/50"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            <p className="text-sm text-gray-600 dark:text-gray-300 leading-relaxed whitespace-pre-line">
              {description}
            </p>

            {details && details.length > 0 && (
              <ul className="rounded-2xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60 space-y-1.5 px-4 py-3 text-sm text-gray-700 dark:text-gray-200">
                {details.map((item, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <span className="mt-2 h-1.5 w-1.5 rounded-full bg-pastel-pink dark:bg-dream-neon-pink shrink-0" />
                    <span className="break-words">{item}</span>
                  </li>
                ))}
              </ul>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {inputConfig && (
                <div>
                  <label className="mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-100">
                    {inputConfig.label}
                  </label>
                  <input
                    type="text"
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    placeholder={inputConfig.placeholder ?? ''}
                    maxLength={inputConfig.maxLength ?? 200}
                    autoFocus
                    disabled={loading}
                    className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-sm text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue transition-colors disabled:opacity-50"
                  />
                </div>
              )}

              <div className="flex items-center justify-end gap-2.5 pt-1">
                <button
                  type="button"
                  onClick={onCancel}
                  disabled={loading}
                  className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50"
                >
                  {cancelLabel ?? t('common.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={loading || isInputMissing}
                  className={`${style.buttonClass} flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50`}
                >
                  {loading && <LoadingSpinner size="sm" hideText />}
                  <span>{confirmLabel}</span>
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

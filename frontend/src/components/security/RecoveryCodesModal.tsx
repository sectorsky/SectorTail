'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One-time modal presenting newly issued MFA backup recovery codes with copy and .txt download actions.
 * JA: 新規発行された MFA バックアップリカバリーコードを一度限り表示し、コピー・.txt ダウンロードを提供するモーダル。
 */

import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { Check, Copy, Download, ShieldAlert, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'

interface RecoveryCodesModalProps {
  open: boolean
  codes: string[]
  onClose: () => void
  confirmLabel?: string
}

/**
 * EN: One-time modal presenting MFA recovery codes with mandatory save-acknowledgment guard prior to closing.
 * JA: 新規発行された MFA リカバリーコードを表示し、保存確認チェック必須で誤閉じを防ぐワンタイムモーダル。
 */
export default function RecoveryCodesModal({
  open,
  codes,
  onClose,
  confirmLabel,
}: RecoveryCodesModalProps) {
  const { t } = useI18n()
  const [copied, setCopied] = useState(false)
  const [acknowledged, setAcknowledged] = useState(false)
  const copyTimerRef = useRef<number | null>(null)

  useEffect(() => {
    if (!open) return
    const timer = window.setTimeout(() => {
      setAcknowledged(false)
      setCopied(false)
    }, 0)
    return () => window.clearTimeout(timer)
  }, [open, codes])

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current)
    }
  }, [])

  const handleCopy = async () => {
    if (!codes.length) return
    try {
      await navigator.clipboard.writeText(codes.join('\n'))
      setCopied(true)
      toast.success(t('mfa.recovery_copied'))
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current)
      copyTimerRef.current = window.setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error(t('common.error'))
    }
  }

  const handleDownload = () => {
    if (!codes.length) return
    const header = `${t('mfa.recovery_modal_title')}\n${new Date().toISOString()}\n\n`
    const blob = new Blob([`${header}${codes.join('\n')}\n`], {
      type: 'text/plain;charset=utf-8',
    })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = 'sectortail-recovery-codes.txt'
    document.body.appendChild(anchor)
    anchor.click()
    document.body.removeChild(anchor)
    URL.revokeObjectURL(url)
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.9, opacity: 0, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-md space-y-4 p-6"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-amber-500">
                <ShieldAlert size={20} />
                <h3 className="text-base font-black text-gray-800 dark:text-white">
                  {t('mfa.recovery_modal_title')}
                </h3>
              </div>
              <button
                type="button"
                disabled={!acknowledged}
                onClick={onClose}
                className="rounded-xl p-1.5 text-gray-400 transition-colors hover:bg-pastel-blue/15 hover:text-gray-600 dark:hover:bg-dream-surface dark:hover:text-gray-200 disabled:opacity-40 disabled:cursor-not-allowed"
                aria-label={t('common.close')}
              >
                <X size={18} />
              </button>
            </div>

            <div className="rounded-2xl border border-amber-300/60 bg-amber-50/80 p-3 text-xs font-bold leading-relaxed text-amber-700 dark:border-amber-500/30 dark:bg-amber-950/30 dark:text-amber-300">
              {t('mfa.recovery_once_notice')}
            </div>

            <div className="grid grid-cols-2 gap-2 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-surface">
              {codes.map((code) => (
                <div
                  key={code}
                  className="rounded-xl bg-white/90 px-3 py-2 text-center font-mono text-sm font-black tracking-wider text-gray-800 shadow-sm dark:bg-dream-bg dark:text-white"
                >
                  {code}
                </div>
              ))}
            </div>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void handleCopy()}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white/80 px-3 py-2.5 text-xs font-bold text-gray-700 transition-colors hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
              >
                {copied ? <Check size={14} className="text-emerald-500" /> : <Copy size={14} />}
                {copied ? t('common.copied') : t('mfa.recovery_copy_btn')}
              </button>
              <button
                type="button"
                onClick={handleDownload}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-2xl border-2 border-pastel-blue/40 bg-white/80 px-3 py-2.5 text-xs font-bold text-gray-700 transition-colors hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
              >
                <Download size={14} />
                {t('mfa.recovery_download_btn')}
              </button>
            </div>

            <label className="flex items-start gap-2.5 rounded-2xl border border-pastel-blue/30 bg-white/70 px-3.5 py-2.5 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface/70 dark:text-gray-200 cursor-pointer">
              <input
                type="checkbox"
                checked={acknowledged}
                onChange={(e) => setAcknowledged(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded accent-pastel-blue"
              />
              <span>{t('mfa.recovery_save_ack')}</span>
            </label>

            <motion.button
              type="button"
              disabled={!acknowledged}
              whileHover={{ scale: acknowledged ? 1.02 : 1 }}
              whileTap={{ scale: acknowledged ? 0.98 : 1 }}
              onClick={onClose}
              className="btn-puffy w-full rounded-2xl py-3 text-sm font-black text-gray-700 dark:text-gray-900 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {confirmLabel || t('mfa.recovery_saved_btn')}
            </motion.button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

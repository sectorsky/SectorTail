'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog prompting password or TOTP re-authentication before executing sensitive operations.
 * JA: 高危険操作の実行前にパスワードまたは TOTP 再認証を要求するモーダルダイアログ。
 */

import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ShieldAlert, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { securityApi } from '@/lib/api'
import { setReauthToken } from '@/lib/reauth'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: ReauthModal captures re-authentication events and exchanges credentials for short-lived reauth tokens.
 * JA: 再認証要求イベントを捕捉し、認証情報を短期再認証トークンと交換します。
 */
export default function ReauthModal() {
  const { t } = useI18n()
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [totp, setTotp] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const handler = () => {
      setPassword('')
      setTotp('')
      setOpen(true)
    }
    window.addEventListener('sectortail:reauth-required', handler)
    return () => window.removeEventListener('sectortail:reauth-required', handler)
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (submitting) return
    setSubmitting(true)
    try {
      const res = await securityApi.reauth(password, totp || undefined)
      setReauthToken(res.data.reauth_token)
      setOpen(false)
      // EN: Dispatch completion event so withReauth can automatically retry the original request.
      // JA: withReauth 側で待機している元のリクエストを自動再試行するため完了イベントを発行。
      window.dispatchEvent(new CustomEvent('sectortail:reauth-completed'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('reauth.failed')))
    } finally {
      setSubmitting(false)
    }
  }

  const cancel = () => {
    setOpen(false)
    window.dispatchEvent(new CustomEvent('sectortail:reauth-cancelled'))
  }

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
          <motion.div
            initial={{ scale: 0.9, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.9, opacity: 0, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-md p-6 space-y-4"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-pastel-pink">
                <ShieldAlert size={22} />
                <h3 className="font-bold text-gray-800 dark:text-white text-base">
                  {t('reauth.modal_title')}
                </h3>
              </div>
              <button
                type="button"
                onClick={cancel}
                className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition-colors"
                aria-label={t('common.cancel')}
              >
                <X size={18} />
              </button>
            </div>

            <p className="text-xs text-gray-500 dark:text-gray-400 leading-relaxed">
              {t('reauth.modal_desc')}
            </p>

            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-600 dark:text-gray-300 mb-1.5">
                  {t('reauth.password_label')}
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoFocus
                  required
                  autoComplete="current-password"
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-sm text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue transition-colors"
                />
              </div>

              {user?.mfa_enabled && (
                <div>
                  <label className="block text-xs font-bold text-gray-600 dark:text-gray-300 mb-1.5">
                    {t('reauth.totp_label')}
                  </label>
                  <input
                    type="text"
                    inputMode="text"
                    maxLength={16}
                    value={totp}
                    onChange={(e) => setTotp(e.target.value.trim())}
                    autoComplete="one-time-code"
                    placeholder={t('mfa.code_or_recovery_placeholder') || '123456 / ABCD-EFGH'}
                    className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-sm text-gray-800 dark:text-white font-mono tracking-wider focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue transition-colors"
                  />
                </div>
              )}

              <div className="flex gap-3 pt-3">
                <button
                  type="button"
                  onClick={cancel}
                  disabled={submitting}
                  className="flex-1 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border font-bold text-sm text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface transition-colors disabled:opacity-60"
                >
                  {t('common.cancel')}
                </button>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  type="submit"
                  disabled={submitting || !password}
                  className="flex-1 py-2.5 btn-puffy btn-puffy-pink font-black text-sm text-gray-700 dark:text-gray-900 shadow-btn disabled:opacity-60"
                >
                  {submitting ? t('reauth.verifying') : t('reauth.confirm_btn')}
                </motion.button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog prompting password or TOTP re-authentication before executing sensitive operations.
 * JA: 高危険操作の実行前にパスワードまたは TOTP 再認証を要求するモーダルダイアログ。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { KeyRound, ShieldAlert, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { securityApi } from '@/lib/api'
import { passkeysApi } from '@/lib/api/passkeys'
import { setReauthToken } from '@/lib/reauth'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import { getPasskeyAssertion, isWebAuthnSupported } from '@/lib/webauthnClient'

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
  const [passkeyBusy, setPasskeyBusy] = useState(false)
  const openRef = useRef(false)

  useEffect(() => {
    openRef.current = open
  }, [open])

  const canUsePasskey = (user?.passkey_count ?? 0) > 0 && isWebAuthnSupported()

  const cancel = useCallback(() => {
    setOpen(false)
    window.dispatchEvent(new CustomEvent('sectortail:reauth-cancelled'))
  }, [])

  useEffect(() => {
    const handler = (event: Event) => {
      if (event instanceof CustomEvent && event.detail && typeof event.detail === 'object') {
        ;(event.detail as { handled?: boolean }).handled = true
      }
      setPassword('')
      setTotp('')
      setOpen(true)
    }
    window.addEventListener('sectortail:reauth-required', handler)
    return () => {
      window.removeEventListener('sectortail:reauth-required', handler)
      // EN: Release any waiting withReauth() Promise if the modal unmounts while still open.
      // JA: モーダル表示中のアンマウント時にも待機中 withReauth() Promise が取り残されないよう解放する。
      if (openRef.current) {
        window.dispatchEvent(new CustomEvent('sectortail:reauth-cancelled'))
      }
    }
  }, [])

  useEffect(() => {
    if (!open) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting && !passkeyBusy) {
        cancel()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, submitting, passkeyBusy, cancel])

  const submitWithPasskey = async () => {
    if (submitting || passkeyBusy) return
    setPasskeyBusy(true)
    try {
      const optsRes = await passkeysApi.reauthOptions()
      const assertion = await getPasskeyAssertion(optsRes.data.options)
      const res = await passkeysApi.reauthVerify(optsRes.data.challenge_id, assertion)
      setReauthToken(res.data.reauth_token)
      setOpen(false)
      window.dispatchEvent(new CustomEvent('sectortail:reauth-completed'))
    } catch (err: any) {
      if (err?.name === 'NotAllowedError' || err?.message === 'WEBAUTHN_CANCELLED') {
        toast(t('auth.passkey.cancelled'))
      } else {
        toast.error(extractErrorMessage(err, t('reauth.failed'), t))
      }
    } finally {
      setPasskeyBusy(false)
    }
  }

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
      toast.error(extractErrorMessage(err, t('reauth.failed'), t))
    } finally {
      setSubmitting(false)
    }
  }

  const modalNode = (
    <AnimatePresence>
      {open && (
        <div
          role="dialog"
          aria-modal="true"
          onClick={(e) => {
            if (e.target === e.currentTarget && !submitting && !passkeyBusy) {
              cancel()
            }
          }}
          className="fixed inset-0 z-[10020] flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm"
        >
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
                disabled={submitting || passkeyBusy}
                className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition-colors disabled:opacity-50"
                aria-label={t('common.cancel')}
              >
                <X size={18} />
              </button>
            </div>

            <p className="text-xs text-gray-500 dark:text-gray-400 leading-relaxed">
              {t('reauth.modal_desc')}
            </p>

            {canUsePasskey && (
              <div className="space-y-3">
                <button
                  type="button"
                  onClick={submitWithPasskey}
                  disabled={submitting || passkeyBusy}
                  className="w-full btn-puffy btn-puffy-green py-2.5 px-4 text-sm font-black text-gray-700 dark:text-gray-900 flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  <KeyRound size={16} />
                  <span>{passkeyBusy ? t('reauth.verifying') : t('reauth.passkey_btn')}</span>
                </button>
                <div className="flex items-center gap-2">
                  <div className="h-px flex-1 bg-pastel-blue/25 dark:bg-dream-border" />
                  <span className="text-xs font-bold text-gray-400">{t('reauth.or_password')}</span>
                  <div className="h-px flex-1 bg-pastel-blue/25 dark:bg-dream-border" />
                </div>
              </div>
            )}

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
                  disabled={submitting || passkeyBusy}
                  className="flex-1 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border font-bold text-sm text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface transition-colors disabled:opacity-60"
                >
                  {t('common.cancel')}
                </button>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  type="submit"
                  disabled={submitting || passkeyBusy || !password}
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

  // EN: Render in document.body via Portal so z-[10020] always sits above high-priority modals (z-[10000]/z-[10001]).
  // JA: 親要素のスタッキングコンテキストに埋もれず z-[10000] 以上のモーダルより前面に出すため Portal で描画する。
  if (typeof document === 'undefined') {
    return modalNode
  }
  return createPortal(modalNode, document.body)
}

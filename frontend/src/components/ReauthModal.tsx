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
import { KeyRound, X } from 'lucide-react'
import toast from 'react-hot-toast'

import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { securityApi } from '@/lib/api'
import { passkeysApi } from '@/lib/api/passkeys'
import { setReauthToken } from '@/lib/reauth'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { cn, extractErrorMessage } from '@/lib/utils'
import { getPasskeyAssertion, isWebAuthnSupported } from '@/lib/webauthnClient'

/**
 * EN: Asks for the password or a passkey again before a sensitive operation, and trades it for a short-lived token.
 * JA: 重要な操作の前に、パスワードかパスキーで本人かどうかを確かめ、短時間だけ有効なトークンを受け取る。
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
            className="card-puffy max-h-[92dvh] w-full max-w-md space-y-4 overflow-y-auto p-6"
          >
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-xl font-extrabold text-gray-800 dark:text-white">{t('reauth.modal_title')}</h2>
              <button
                type="button"
                onClick={cancel}
                disabled={submitting || passkeyBusy}
                aria-label={t('common.cancel')}
                className="-mr-2 -mt-1.5 inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-2xl text-gray-500 hover:bg-pastel-blue/20 disabled:opacity-50 dark:text-gray-300 dark:hover:bg-dream-border/50"
              >
                <X size={21} aria-hidden="true" />
              </button>
            </div>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('reauth.modal_desc')}</p>
            {canUsePasskey && (
              <div className="space-y-3">
                <button type="button" onClick={submitWithPasskey} disabled={submitting || passkeyBusy} className="btn-puffy flex min-h-12 w-full items-center justify-center gap-2 px-4 text-base disabled:opacity-50">
                  <KeyRound size={18} aria-hidden="true" /> {t(passkeyBusy ? 'reauth.verifying' : 'reauth.passkey_btn')}
                </button>
                <p className="text-center text-sm text-gray-600 dark:text-gray-300">{t('reauth.or_password')}</p>
              </div>
            )}
            <form onSubmit={submit} className="space-y-4">
              <Field label={t('reauth.password_label')}>
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus required autoComplete="current-password" className={INPUT_CLASS} />
              </Field>
              {user?.mfa_enabled && (
                <Field label={t('reauth.totp_label')} hint={t('mfa.code_or_recovery_hint')}>
                  <input maxLength={16} value={totp} onChange={(e) => setTotp(e.target.value.trim())} autoComplete="one-time-code" placeholder="123456" className={INPUT_CLASS} />
                </Field>
              )}
              <div className="flex gap-2.5 pt-1">
                <button type="button" onClick={cancel} disabled={submitting || passkeyBusy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
                <button type="submit" disabled={submitting || passkeyBusy || !password} className={cn(canUsePasskey ? 'btn-plain' : 'btn-puffy', 'min-h-12 flex-1 px-5 text-base disabled:opacity-50')}>{t(submitting ? 'reauth.verifying' : 'reauth.confirm_btn')}</button>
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

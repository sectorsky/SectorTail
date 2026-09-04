'use client'
/**
 * [今回追加] 高危険操作の再認証モーダル。
 *
 * ・lib/reauth.ts の withReauth() が 403 + i18n:auth.reauth_required を検出した際に
 *   'sectortail:reauth-required' イベントで開かれる。
 * ・パスワード (+ MFA 有効ユーザーは TOTP コード) を /api/security/reauth で検証し、
 *   発行された短期トークン (scope=reauth) を保持して元の操作を自動再試行する。
 * ・AppLayout にマウントするため、全ての認証済みページで利用できる。
 * ・全ての文言は i18n キー (reauth.*) 経由 (ja_JP / en_US 対応)。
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
      // 再試行のトリガ (withReauth 側で待ち受けている)
      window.dispatchEvent(new CustomEvent('sectortail:reauth-completed'))
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('reauth.failed'), t))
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
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && cancel()}
        >
          <motion.div
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 320 }}
            className="card-puffy w-full max-w-sm p-6"
          >
            <div className="mb-4 flex items-start justify-between">
              <div className="flex items-center gap-2">
                <ShieldAlert size={20} className="text-amber-500" />
                <h3 className="font-black text-gray-800 dark:text-white">{t('reauth.modal_title')}</h3>
              </div>
              <button
                onClick={cancel}
                className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
                aria-label={t('common.cancel')}
              >
                <X size={16} />
              </button>
            </div>
            <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">{t('reauth.modal_desc')}</p>

            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-sm font-bold text-gray-600 dark:text-gray-300">
                  {t('reauth.password_label')}
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-2.5 font-semibold focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
                />
              </div>
              {/* MFA 有効ユーザーのみ TOTP コードを要求する */}
              {user?.mfa_enabled && (
                <div>
                  <label className="mb-1.5 block text-sm font-bold text-gray-600 dark:text-gray-300">
                    {t('reauth.totp_label')}
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    value={totp}
                    onChange={(e) => setTotp(e.target.value)}
                    required
                    placeholder={t('reauth.totp_placeholder')}
                    className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-2.5 text-center text-lg font-semibold tracking-[0.4em] focus:border-pastel-blue focus:outline-none dark:border-dream-surface dark:text-white"
                  />
                </div>
              )}
              <motion.button
                type="submit"
                disabled={submitting}
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                className="btn-puffy w-full rounded-2xl py-3 font-black text-gray-700 disabled:opacity-70"
              >
                {submitting ? t('reauth.verifying') : t('reauth.confirm_btn')}
              </motion.button>
            </form>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

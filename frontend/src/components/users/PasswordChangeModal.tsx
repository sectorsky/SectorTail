'use client'

/**
 * EN: Password change modal for the authenticated user, revoking existing sessions upon success.
 * JA: 認証済みユーザー自身のパスワードを変更し、成功時に既存セッションを失効させるモーダルダイアログ。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { userApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// EN: MFA configuration for self-service password update. JA: パスワード変更画面での MFA 設定。
import MfaSetupCard from '@/components/security/MfaSetupCard'

interface Props {
  open: boolean
  onClose: () => void
}

export default function PasswordChangeModal({ open, onClose }: Props) {
  const { t } = useI18n()
  const { logout } = useAuth()
  const [form, setForm] = useState({ current: '', next: '', confirm: '' })
  const [submitting, setSubmitting] = useState(false)

  if (!open) return null

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (form.next !== form.confirm) {
      toast.error(t('users.password_mismatch'))
      return
    }
    setSubmitting(true)
    try {
      await userApi.changeMyPassword({ current_password: form.current, new_password: form.next })
      toast.success(t('users.password_change_success'))
      // 変更により既存セッションは全て失効するためログイン画面へ戻す
      setTimeout(() => logout(), 800)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('users.password_change_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  const FIELDS = [
    { key: 'current', label: t('users.current_password'),     autoComplete: 'current-password' },
    { key: 'next',    label: t('users.new_password'),         autoComplete: 'new-password'     },
    { key: 'confirm', label: t('users.new_password_confirm'), autoComplete: 'new-password'     },
  ] as const

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} exit={{ scale: 0.9 }} className="card-puffy w-full max-w-md p-8 relative">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100" aria-label={t('common.cancel')}>
          <X size={18} />
        </button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-2">{t('users.change_my_password')}</h2>
        <p className="text-xs text-gray-400 mb-5">{t('users.password_rules_hint')}</p>
        <form onSubmit={submit} className="space-y-4">
          {FIELDS.map(({ key, label, autoComplete }) => (
            <div key={key}>
              <label className="block text-xs font-bold text-gray-500 mb-1">{label}</label>
              <input type="password" required autoComplete={autoComplete}
                value={form[key]} onChange={e => setForm({ ...form, [key]: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none" />
            </div>
          ))}
          <button type="submit" disabled={submitting}
            className="w-full btn-puffy py-3 text-gray-700 font-black disabled:opacity-70">
            {submitting ? t('common.saving') : t('users.save_btn')}
          </button>
        </form>
        {/* EN: Self-service MFA enrollment/disabling (editable when policy is optional/disabled).
            JA: 本人の MFA 有効化 / 無効化セクション (運用区分が必須以外の場合に操作可能)。 */}
        <div className="mt-6 border-t border-pastel-blue/20 pt-4 dark:border-dream-border">
          <MfaSetupCard />
        </div>
      </motion.div>
    </motion.div>
  )
}

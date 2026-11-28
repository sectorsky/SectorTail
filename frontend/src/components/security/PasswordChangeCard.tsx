'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal password update card keeping the active session while revoking all other sessions.
 * JA: 現在のセッションを維持しつつ他端末セッションをすべて失効する個人パスワード変更カード。
 */

import { useState } from 'react'
import { Eye, EyeOff, Lock } from 'lucide-react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface PasswordChangeCardProps {
  /**
   * EN: Optional callback invoked once password update and user profile refresh complete.
   * JA: パスワード更新およびユーザー情報再同期が完了した直後に実行される任意コールバック。
   */
  onSuccess?: () => void
}

export default function PasswordChangeCard({ onSuccess }: PasswordChangeCardProps = {}) {
  const { refreshUser } = useAuth()
  const { t } = useI18n()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showCurrent, setShowCurrent] = useState(false)
  const [showNext, setShowNext] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [busy, setBusy] = useState(false)

  const pwMismatch = Boolean(next && confirm && next !== confirm)
  const pwReady = Boolean(current && next.length >= 12 && confirm)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!pwReady || pwMismatch || busy) return
    setBusy(true)
    try {
      await userApi.changeMyPassword({ current_password: current, new_password: next })
      await refreshUser()
      toast.success(t('users.password_change_success'))
      setCurrent('')
      setNext('')
      setConfirm('')
      onSuccess?.()
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusy(false)
    }
  }

  const inputCls =
    'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white/90 px-4 py-2.5 pr-10 text-sm font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white dark:focus:border-dream-neon-blue'

  const renderField = (
    value: string,
    setter: (v: string) => void,
    shown: boolean,
    toggle: () => void,
    placeholder: string,
    autoComplete: string,
  ) => (
    <div className="relative">
      <input
        type={shown ? 'text' : 'password'}
        value={value}
        onChange={(e) => setter(e.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        required
        className={inputCls}
      />
      <button
        type="button"
        onClick={toggle}
        aria-label={shown ? t('users.password_hide') : t('users.password_show')}
        className="absolute inset-y-0 right-0 flex items-center px-3 text-gray-400 hover:text-pastel-blue"
      >
        {shown ? <EyeOff size={16} /> : <Eye size={16} />}
      </button>
    </div>
  )

  return (
    <div className="card-puffy flex h-full flex-col p-5">
      <div className="mb-2 flex items-center gap-2">
        <Lock size={18} className="text-pastel-blue" />
        <h3 className="font-black text-gray-800 dark:text-white">{t('users.password_change')}</h3>
      </div>
      <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">
        {t('security.password_revokes_others_hint')}
      </p>

      <form onSubmit={handleSubmit} className="flex flex-1 flex-col justify-between gap-3">
        <div className="space-y-3">
          {renderField(current, setCurrent, showCurrent, () => setShowCurrent((v) => !v), t('users.current_password'), 'current-password')}
          {renderField(next, setNext, showNext, () => setShowNext((v) => !v), t('users.new_password'), 'new-password')}
          {renderField(confirm, setConfirm, showConfirm, () => setShowConfirm((v) => !v), t('users.new_password_confirm'), 'new-password')}

          <p className="text-[11px] font-semibold text-gray-500 dark:text-gray-400">
            {t('users.password_rules_hint')}
          </p>

          {pwMismatch && (
            <p className="text-xs font-bold text-red-500">{t('users.password_mismatch')}</p>
          )}
        </div>

        <motion.button
          type="submit"
          whileHover={{ scale: 1.01 }}
          whileTap={{ scale: 0.99 }}
          disabled={busy || !pwReady || pwMismatch}
          className="btn-puffy w-full rounded-2xl py-2.5 text-sm font-black text-gray-700 disabled:opacity-50 disabled:cursor-not-allowed dark:text-gray-900"
        >
          {busy ? t('common.saving') : t('users.password_change')}
        </motion.button>
      </form>
    </div>
  )
}

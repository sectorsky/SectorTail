'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Initial password hardening form for the first-run administrator onboarding wizard.
 * JA: 初回ログイン管理者向けウィザードの初期パスワード変更フォーム。
 */
import { useState } from 'react'
import { Eye, EyeOff, KeyRound } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface WizardPasswordStepProps {
  onCompleted: () => void
  onSkipAll: () => void
}

const INPUT_CLS =
  'w-full px-3.5 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'bg-white/80 dark:bg-dream-surface dark:text-white font-semibold text-sm focus:outline-none focus:border-pastel-blue'

/**
 * EN: Validates and submits administrator password update while keeping wizard mounted for next steps.
 * JA: 管理者パスワードの入力検証・変更を実行し、次のステップへ遷移させるフォームコンポーネント。
 */
export default function WizardPasswordStep({ onCompleted, onSkipAll }: WizardPasswordStepProps) {
  const { refreshUser } = useAuth()
  const { t } = useI18n()
  const [currentPw, setCurrentPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [confirmPw, setConfirmPw] = useState('')
  const [showCurrentPw, setShowCurrentPw] = useState(false)
  const [showNewPw, setShowNewPw] = useState(false)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (newPw !== confirmPw) {
      toast.error(t('onboarding.password_mismatch'))
      return
    }
    setSaving(true)
    try {
      await userApi.changeMyPassword({ current_password: currentPw, new_password: newPw })
      await refreshUser()
      toast.success(t('users.password_change_success'))
      setCurrentPw('')
      setNewPw('')
      setConfirmPw('')
      onCompleted()
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('users.password_change_error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="flex items-center gap-2 text-sm font-black text-gray-800 dark:text-white">
        <KeyRound size={17} className="text-blue-500 dark:text-dream-neon-blue" />
        <span>{t('onboarding.step1_title')}</span>
      </div>
      <p className="text-xs text-gray-500 dark:text-gray-400">{t('onboarding.step1_desc')}</p>

      <div>
        <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
          {t('users.current_password')}
        </label>
        <div className="relative">
          <input
            type={showCurrentPw ? 'text' : 'password'}
            required
            value={currentPw}
            onChange={e => setCurrentPw(e.target.value)}
            className={`${INPUT_CLS} pr-10`}
          />
          <button
            type="button"
            onClick={() => setShowCurrentPw(p => !p)}
            aria-label={showCurrentPw ? t('login.hide_password') : t('login.show_password')}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
          >
            {showCurrentPw ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        </div>
      </div>

      <div>
        <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
          {t('users.new_password')}
        </label>
        <div className="relative">
          <input
            type={showNewPw ? 'text' : 'password'}
            required
            value={newPw}
            onChange={e => setNewPw(e.target.value)}
            className={`${INPUT_CLS} pr-10`}
          />
          <button
            type="button"
            onClick={() => setShowNewPw(p => !p)}
            aria-label={showNewPw ? t('login.hide_password') : t('login.show_password')}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
          >
            {showNewPw ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        </div>
        <p className="text-[11px] text-gray-400 mt-1">{t('users.password_rules_hint')}</p>
      </div>

      <div>
        <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
          {t('onboarding.confirm_password')}
        </label>
        <input
          type="password"
          required
          value={confirmPw}
          onChange={e => setConfirmPw(e.target.value)}
          className={INPUT_CLS}
        />
      </div>

      <div className="flex gap-2 pt-1">
        <button
          type="button"
          onClick={onSkipAll}
          disabled={saving}
          className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-500 dark:text-gray-300"
        >
          {t('onboarding.skip_all')}
        </button>
        <button type="submit" disabled={saving} className="flex-1 btn-puffy py-2.5 text-sm font-black text-gray-700 disabled:opacity-60">
          {saving ? t('common.saving') : t('onboarding.save_and_next')}
        </button>
      </div>
    </form>
  )
}

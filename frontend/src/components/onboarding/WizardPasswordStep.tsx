'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Replaces the initial administrator password as one step of the setup guide.
 * JA: はじめの案内の中で、最初に設定されている管理者パスワードを変更する手順。
 */
import { useId, useState, type FormEvent } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

const INPUT =
  'min-h-11 w-full rounded-2xl border-2 border-pastel-blue/50 bg-white py-2 pl-3.5 pr-12 text-base font-semibold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface PasswordFieldProps {
  label: string
  hint?: string
  autoComplete: 'current-password' | 'new-password'
  value: string
  onChange: (value: string) => void
}

function PasswordField({ label, hint, autoComplete, value, onChange }: PasswordFieldProps) {
  const { t } = useI18n()
  const id = useId()
  const [visible, setVisible] = useState(false)
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-bold text-gray-700 dark:text-gray-200">{label}</label>
      <div className="relative">
        <input id={id} type={visible ? 'text' : 'password'} required autoComplete={autoComplete} value={value} onChange={(event) => onChange(event.target.value)} className={INPUT} />
        <button
          type="button"
          onClick={() => setVisible(!visible)}
          aria-label={t(visible ? 'users.password_hide' : 'users.password_show')}
          className="absolute right-1 top-1/2 inline-flex min-h-10 min-w-10 -translate-y-1/2 items-center justify-center rounded-xl text-gray-500 dark:text-gray-300"
        >
          {visible ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
        </button>
      </div>
      {hint && <p className="mt-1.5 text-sm text-gray-600 dark:text-gray-300">{hint}</p>}
    </div>
  )
}

export default function WizardPasswordStep({ onCompleted, onSkip }: { onCompleted: () => void; onSkip: () => void }) {
  const { refreshUser } = useAuth()
  const { t } = useI18n()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (next !== confirmation) {
      toast.error(t('onboarding.password_mismatch'))
      return
    }
    setSaving(true)
    try {
      await userApi.changeMyPassword({ current_password: current, new_password: next })
      await refreshUser()
      toast.success(t('users.password_change_success'))
      onCompleted()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('users.password_change_error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <PasswordField label={t('users.current_password')} autoComplete="current-password" value={current} onChange={setCurrent} />
      <PasswordField label={t('users.new_password')} autoComplete="new-password" hint={t('users.password_rules_hint')} value={next} onChange={setNext} />
      <PasswordField label={t('onboarding.confirm_password')} autoComplete="new-password" value={confirmation} onChange={setConfirmation} />
      <div className="flex flex-wrap items-center gap-3 pt-2">
        <button type="button" onClick={onSkip} className="btn-plain min-h-12 px-5 text-sm">{t('onboarding.skip_step')}</button>
        <button type="submit" disabled={saving} className="btn-puffy ml-auto min-h-12 px-6 text-sm sm:text-base">{saving ? t('common.saving') : t('onboarding.save_and_next')}</button>
      </div>
    </form>
  )
}

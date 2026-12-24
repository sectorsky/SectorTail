'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Changes the reader's own password. Also shown on its own when the password has to be replaced before anything else.
 * JA: 自分のパスワードを変える。最初にパスワードの変更が必要な場合は、このカードだけを表示する。
 */
import { useState, type FormEvent } from 'react'
import { Lock } from 'lucide-react'
import toast from 'react-hot-toast'
import Field from '@/components/ui/Field'
import PasswordInput from '@/components/ui/PasswordInput'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

const MIN_LENGTH = 12

export function PasswordChangeForm({ onSuccess }: { onSuccess?: () => void }) {
  const { refreshUser } = useAuth()
  const { t } = useI18n()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const mismatch = Boolean(next && confirm && next !== confirm)
  const ready = Boolean(current && next.length >= MIN_LENGTH && confirm) && !mismatch

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!ready || busy) return
    setBusy(true)
    try {
      await userApi.changeMyPassword({ current_password: current, new_password: next })
      await refreshUser()
      toast.success(t('users.password_change_success'))
      setCurrent('')
      setNext('')
      setConfirm('')
      onSuccess?.()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('users.password_change_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)} className="space-y-4">
      <Field label={t('users.current_password')}>
        <PasswordInput required autoComplete="current-password" value={current} onChange={(event) => setCurrent(event.target.value)} />
      </Field>
      <Field label={t('users.new_password')} hint={t('users.password_rules_hint')}>
        <PasswordInput required autoComplete="new-password" value={next} onChange={(event) => setNext(event.target.value)} />
      </Field>
      <Field label={t('users.new_password_confirm')} error={mismatch ? t('users.password_mismatch') : undefined}>
        <PasswordInput required autoComplete="new-password" value={confirm} onChange={(event) => setConfirm(event.target.value)} />
      </Field>
      <button type="submit" disabled={busy || !ready} className="btn-puffy min-h-12 px-6 text-base disabled:opacity-50">{t(busy ? 'common.saving' : 'users.password_change_btn')}</button>
    </form>
  )
}

export default function PasswordChangeCard({ onSuccess }: { onSuccess?: () => void }) {
  const { t } = useI18n()
  return (
    <SectionCard title={t('users.password_change')} icon={Lock} description={t('security.password_revokes_others_hint')}>
      <PasswordChangeForm onSuccess={onSuccess} />
    </SectionCard>
  )
}

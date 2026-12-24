'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How many recovery codes are left, and issuing a new set.
 * JA: リカバリーコードの残りの数と、新しいコードの発行。
 */
import { useEffect, useId, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import PasswordInput from '@/components/ui/PasswordInput'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi } from '@/lib/api'
import { cn, extractErrorMessage } from '@/lib/utils'

const FEW_LEFT = 2

export default function RecoveryCodesSection() {
  const { t } = useI18n()
  const { user, refreshUser } = useAuth()
  const formId = useId()
  const [remaining, setRemaining] = useState(user?.mfa_recovery_codes_remaining ?? 0)
  const [asking, setAsking] = useState(false)
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [issued, setIssued] = useState<string[] | null>(null)

  useEffect(() => {
    let active = true
    securityApi.recoveryCodesStatus()
      .then(({ data }) => { if (active && typeof data?.remaining === 'number') setRemaining(data.remaining) })
      .catch(() => {})
    return () => { active = false }
  }, [])

  const close = () => { setAsking(false); setPassword(''); setCode('') }
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    try {
      const { data } = await securityApi.regenerateRecoveryCodes(password, code.trim() || undefined)
      if (typeof data?.remaining === 'number') setRemaining(data.remaining)
      setIssued(Array.isArray(data?.recovery_codes) ? data.recovery_codes : [])
      close()
      void refreshUser()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('mfa.recovery_regenerate_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <div className="min-w-0 flex-1 basis-56">
        <p className="text-sm font-extrabold text-gray-800 dark:text-white">{t('mfa.recovery_title')}</p>
        <p className={cn('text-sm', remaining > FEW_LEFT ? 'text-gray-600 dark:text-gray-300' : 'font-bold text-amber-800 dark:text-amber-200')}>{t('mfa.recovery_remaining', { count: remaining })}</p>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('mfa.recovery_desc')}</p>
      </div>
      <button type="button" onClick={() => setAsking(true)} className="btn-plain min-h-11 px-4 text-sm">{t('mfa.recovery_regenerate_btn')}</button>
      <Dialog
        open={asking}
        onClose={close}
        size="sm"
        closeOnBackdrop={false}
        title={t('mfa.recovery_regenerate_btn')}
        description={t('mfa.recovery_regenerate_warn')}
        footer={(
          <>
            <button type="button" onClick={close} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
            <button type="submit" form={formId} disabled={busy || !password || !code} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('mfa.recovery_regenerate_confirm')}</button>
          </>
        )}
      >
        <form id={formId} onSubmit={(event) => void submit(event)} className="space-y-4">
          <Field label={t('mfa.disable_password_label')}>
            <PasswordInput required autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
          </Field>
          <Field label={t('mfa.confirm_code_label')}>
            <input required inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} className={INPUT_CLASS} />
          </Field>
        </form>
      </Dialog>
      <RecoveryCodesModal open={issued !== null} codes={issued ?? []} onClose={() => setIssued(null)} />
    </div>
  )
}

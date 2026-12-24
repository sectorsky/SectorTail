'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The reader's own two-step sign-in: turning it on with an authenticator app, turning it off, and recovery codes.
 * JA: 自分の 2 段階認証。認証アプリを使って始める、やめる、リカバリーコードを管理する。
 */
import { useId, useState, type FormEvent } from 'react'
import { AlertTriangle, CheckCircle2, ShieldCheck } from 'lucide-react'
import toast from 'react-hot-toast'
import MfaQrSecretBox from '@/components/security/MfaQrSecretBox'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import RecoveryCodesSection from '@/components/security/RecoveryCodesSection'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import PasswordInput from '@/components/ui/PasswordInput'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi } from '@/lib/api'
import { cn, extractErrorMessage } from '@/lib/utils'

export default function MfaSetupCard() {
  const { t } = useI18n()
  const { user, setUser, refreshUser } = useAuth()
  const setupForm = useId()
  const disableForm = useId()
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null)
  const [disabling, setDisabling] = useState(false)
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [issued, setIssued] = useState<string[] | null>(null)
  if (!user) return null
  const enabled = Boolean(user.mfa_enabled)
  const policyRequired = user.mfa_policy === 'required'

  const run = async (action: () => Promise<void>, failure: string) => {
    setBusy(true)
    try {
      await action()
    } catch (err) {
      toast.error(extractErrorMessage(err, t(failure), t))
    } finally {
      setBusy(false)
    }
  }
  const close = () => { setSetup(null); setDisabling(false); setCode(''); setPassword('') }

  const start = () => run(async () => { setSetup((await securityApi.mfaSetup()).data) }, 'mfa.setup_load_error')
  const confirm = (event: FormEvent) => {
    event.preventDefault()
    void run(async () => {
      const { data } = await securityApi.mfaConfirm(code)
      const codes: string[] = Array.isArray(data?.recovery_codes) ? data.recovery_codes : []
      toast.success(t('mfa.enable_success'))
      close()
      if (codes.length > 0) setIssued(codes)
      setUser({ ...user, mfa_enabled: true, mfa_required: false, mfa_recovery_codes_remaining: codes.length || user.mfa_recovery_codes_remaining })
      void refreshUser()
    }, 'mfa.enable_error')
  }
  const disable = (event: FormEvent) => {
    event.preventDefault()
    void run(async () => {
      await securityApi.mfaDisable(password, code)
      toast.success(t('mfa.disable_success'))
      close()
      setUser({ ...user, mfa_enabled: false })
      void refreshUser()
    }, 'mfa.disable_error')
  }
  const changePrompt = (show: boolean) => run(async () => {
    await securityApi.mfaSetupDismissed(!show)
    setUser({ ...user, mfa_setup_dismissed: !show })
    void refreshUser()
  }, 'mfa.setup_dismissed_error')

  const Icon = enabled ? CheckCircle2 : AlertTriangle
  const footer = (form: string, action: string, danger = false) => (
    <>
      <button type="button" onClick={close} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
      <button type="submit" form={form} disabled={busy || !code} className={cn(danger ? 'btn-puffy btn-puffy-danger' : 'btn-puffy', 'min-h-12 flex-1 px-5 text-base disabled:opacity-50')}>{t(action)}</button>
    </>
  )

  return (
    <SectionCard title={t('mfa.title')} icon={ShieldCheck} description={t('mfa.desc')}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
          <Icon size={20} aria-hidden="true" className={cn('shrink-0', enabled ? 'text-emerald-600 dark:text-dream-neon-green' : 'text-amber-600 dark:text-amber-300')} />
          {t(enabled ? 'mfa.on_sentence' : 'mfa.off_sentence')}
        </p>
        {/* EN: An account that must use it sets it up while signing in, so there is no button here.
            JA: 必須のアカウントはログインの途中で設定するため、ここにはボタンを出さない。 */}
        {!enabled && !policyRequired && <button type="button" onClick={() => void start()} disabled={busy} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">{t('mfa.setup_btn')}</button>}
        {enabled && !policyRequired && <button type="button" onClick={() => setDisabling(true)} className="btn-plain min-h-11 px-4 text-sm">{t('mfa.disable_btn')}</button>}
      </div>
      {policyRequired && <p className="text-sm text-gray-700 dark:text-gray-200">{t(enabled ? 'mfa.policy_required_cannot_disable' : 'mfa.required_login_notice')}</p>}
      {enabled && <RecoveryCodesSection />}
      {!enabled && !policyRequired && (
        <Switch checked={!user.mfa_setup_dismissed} onChange={(checked) => void changePrompt(checked)} disabled={busy} label={t('mfa.setup_prompt_label')} description={t('mfa.setup_prompt_hint')} />
      )}

      <Dialog open={setup !== null} onClose={close} closeOnBackdrop={false} title={t('mfa.setup_title')} description={t('mfa.setup_desc')} footer={footer(setupForm, 'mfa.confirm_btn')}>
        {setup && (
          <form id={setupForm} onSubmit={confirm} className="space-y-5">
            <MfaQrSecretBox uri={setup.uri} secret={setup.secret} />
            <Field label={t('mfa.confirm_code_label')}>
              <input required inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} placeholder="123456" className={cn(INPUT_CLASS, 'text-center text-lg tracking-[0.3em]')} />
            </Field>
          </form>
        )}
      </Dialog>
      <Dialog open={disabling} onClose={close} size="sm" closeOnBackdrop={false} title={t('mfa.disable_title')} description={t('mfa.disable_section')} footer={footer(disableForm, 'mfa.disable_confirm_btn', true)}>
        <form id={disableForm} onSubmit={disable} className="space-y-4">
          <Field label={t('mfa.disable_password_label')}>
            <PasswordInput required autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} />
          </Field>
          <Field label={t('mfa.disable_code_label')} hint={t('mfa.disable_code_hint')}>
            <input required autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} className={INPUT_CLASS} />
          </Field>
        </form>
      </Dialog>
      <RecoveryCodesModal open={issued !== null} codes={issued ?? []} onClose={() => setIssued(null)} />
    </SectionCard>
  )
}

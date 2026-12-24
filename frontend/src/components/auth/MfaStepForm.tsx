'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Two-factor authentication (TOTP) step form extracted from login view.
 * JA: ログイン画面から分離された 2 要素認証 (TOTP) 第 2 段階認証フォームコンポーネント。
 */
import { KeyRound } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import MfaQrSecretBox from '@/components/security/MfaQrSecretBox'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { cn } from '@/lib/utils'
import { isWebAuthnSupported } from '@/lib/webauthnClient'

interface MfaStepFormProps {
  t: (key: string, params?: Record<string, string | number>) => string
  mfaCode: string
  setMfaCode: (val: string) => void
  mfaSuggested: boolean
  mfaSetup: { uri: string; secret: string } | null
  mfaSetupLoading: boolean
  mfaDismiss: boolean
  setMfaDismiss: (val: boolean) => void
  hasPasskeys?: boolean
  hasTotp?: boolean
  submitting: boolean
  onSubmit: (e: React.FormEvent) => void
  onPasskeyVerify?: () => void
  onSkip: () => void
  onCancel: () => void
}

/**
 * EN: Second step of signing in: a code or passkey, or setting up an authenticator app for the first time.
 * JA: ログインの 2 段階目。コードかパスキーで確認する、または認証アプリを初めて設定する。
 */
export default function MfaStepForm({
  t,
  mfaCode,
  setMfaCode,
  mfaSuggested,
  mfaSetup,
  mfaSetupLoading,
  mfaDismiss,
  setMfaDismiss,
  hasPasskeys = false,
  hasTotp = true,
  submitting,
  onSubmit,
  onPasskeyVerify,
  onSkip,
  onCancel,
}: MfaStepFormProps) {
  const isSetupMode = Boolean(mfaSetup || mfaSetupLoading)
  const canPasskey = Boolean(!isSetupMode && hasPasskeys && onPasskeyVerify && isWebAuthnSupported())

  const headerTitle = t(
    mfaSuggested
      ? 'mfa.setup_suggested_title'
      : isSetupMode
        ? 'mfa.setup_title'
        : 'mfa.code_title',
  )
  const headerDesc = t(
    mfaSuggested
      ? 'mfa.setup_suggested_desc'
      : isSetupMode
        ? 'mfa.setup_desc'
        : 'mfa.code_or_recovery_desc',
  )

  const codeField = (
    <Field label={t('mfa.code_label')}>
      <input
        inputMode={isSetupMode ? 'numeric' : 'text'}
        maxLength={16}
        autoComplete="one-time-code"
        autoFocus={!isSetupMode}
        value={mfaCode}
        onChange={(event) => setMfaCode(event.target.value)}
        placeholder={isSetupMode ? '123456' : t('mfa.code_or_recovery_placeholder')}
        required
        className={cn(INPUT_CLASS, 'min-h-12 text-center text-lg tracking-[0.2em]')}
      />
    </Field>
  )
  const back = <button type="button" onClick={onCancel} className="min-h-11 w-full rounded-2xl text-sm font-bold text-gray-600 hover:bg-pastel-blue/15 dark:text-gray-300 dark:hover:bg-dream-border/40">{t('mfa.back_to_login')}</button>

  return (
    <form onSubmit={onSubmit} className={cn('space-y-5', isSetupMode && 'md:grid md:grid-cols-2 md:gap-8 md:space-y-0')}>
      {isSetupMode && (
        <div>
          {mfaSetup ? <MfaQrSecretBox uri={mfaSetup.uri} secret={mfaSetup.secret} /> : <LoadingSpinner size="sm" className="py-24" />}
        </div>
      )}
      <div className="space-y-4">
        <div className="space-y-1.5">
          <h2 className="text-lg font-extrabold text-gray-800 dark:text-white">{headerTitle}</h2>
          <p className="text-sm text-gray-600 dark:text-gray-300">{hasTotp ? headerDesc : t('auth.passkey.second_factor_only_desc')}</p>
        </div>
        {canPasskey && (
          <button type="button" onClick={onPasskeyVerify} disabled={submitting} className={cn(hasTotp ? 'btn-plain' : 'btn-puffy', 'flex min-h-12 w-full items-center justify-center gap-2 px-4 text-base disabled:opacity-50')}>
            <KeyRound size={18} aria-hidden="true" /> {t(submitting ? 'mfa.verifying' : 'auth.passkey.verify_second_factor_btn')}
          </button>
        )}
        {hasTotp && (
          <>
            {codeField}
            <button type="submit" disabled={submitting || mfaSetupLoading} className="btn-puffy min-h-12 w-full px-4 text-base disabled:opacity-50">{t(submitting ? 'mfa.verifying' : isSetupMode ? 'mfa.confirm_btn' : 'mfa.verify_btn')}</button>
          </>
        )}
        {mfaSuggested && (
          <div className="space-y-2">
            <button type="button" onClick={onSkip} disabled={submitting} className="btn-plain min-h-11 w-full px-4 text-sm disabled:opacity-50">{t('mfa.setup_skip_btn')}</button>
            <label className="flex min-h-11 cursor-pointer items-center gap-3 px-1 text-sm text-gray-700 dark:text-gray-200">
              <input type="checkbox" checked={mfaDismiss} onChange={(event) => setMfaDismiss(event.target.checked)} className="h-5 w-5 shrink-0 accent-blue-500" />
              {t('mfa.setup_dont_show_again')}
            </label>
          </div>
        )}
        {back}
      </div>
    </form>
  )
}

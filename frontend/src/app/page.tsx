'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Root home page redirecting authenticated users to their destination and rendering login controls.
 * JA: 認証済みユーザーを遷移先へ誘導し、未認証ユーザーにログインフォームを表示するルートページ。
 */
import { useState } from 'react'
import Link from 'next/link'
import { Award, Heart, Info, LifeBuoy } from 'lucide-react'
import LoginAlternativeMethods from '@/components/auth/LoginAlternativeMethods'
import LoginRecoveryHelpModal from '@/components/auth/LoginRecoveryHelpModal'
import MfaStepForm from '@/components/auth/MfaStepForm'
import { getSafeNextUrl, useLoginAuth } from '@/components/auth/useLoginAuth'
import AboutAppModal from '@/components/about/AboutAppModal'
import LanguageSelector from '@/components/LanguageSelector'
import LoadingSpinner from '@/components/LoadingSpinner'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import ThemeToggle from '@/components/ThemeToggle'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import PasswordInput from '@/components/ui/PasswordInput'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'
import { cn } from '@/lib/utils'

export default function LoginPage() {
  const {
    t,
    lang,
    user,
    isLoading,
    mounted,
    username,
    setUsername,
    password,
    setPassword,
    submitting,
    mfaToken,
    mfaCode,
    setMfaCode,
    mfaSetup,
    mfaSetupLoading,
    mfaSuggested,
    mfaDismiss,
    setMfaDismiss,
    mfaHasPasskeys,
    mfaHasTotp,
    recoveryCodes,
    handleSubmit,
    handleMfaSubmit,
    handlePasskeyMfaVerify,
    handleAlternativeSignedIn,
    handleMfaSkip,
    resetMfaFlow,
    completeRecoveryView,
  } = useLoginAuth()

  const [aboutOpen, setAboutOpen] = useState(false)
  const [recoveryHelpOpen, setRecoveryHelpOpen] = useState(false)

  const corner = (
    <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
      <ThemeToggle />
      <LanguageSelector />
    </div>
  )

  if (!mounted || isLoading || (Boolean(user) && !recoveryCodes)) {
    return (
      <div className="relative flex min-h-screen items-center justify-center bg-gradient-light dark:bg-gradient-dark">
        {corner}
        <LoadingSpinner size="lg" message={t('common.splash_loading')} />
      </div>
    )
  }

  const isMfaSetupView = Boolean(mfaToken && (mfaSetup || mfaSetupLoading))
  const footerLink = 'inline-flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-sm font-bold text-gray-600 hover:text-blue-600 dark:text-gray-300 dark:hover:text-dream-neon-blue'

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-x-hidden bg-gradient-light px-4 pb-6 pt-20 dark:bg-gradient-dark sm:py-10">
      {corner}
      <main className={cn('card-puffy w-full p-6 sm:p-9', isMfaSetupView ? 'max-w-md md:max-w-3xl' : 'max-w-md')}>
        <div className="mb-7 flex flex-col items-center gap-3 text-center">
          <img src={appInfo.logo} alt="" className="h-16 w-16 object-contain" />
          <div>
            <h1 className="text-3xl font-extrabold text-gray-800 dark:text-white">{appInfo.name}</h1>
            <p className="mt-0.5 text-sm text-gray-600 dark:text-gray-300">{resolveLocalizedText(appInfo.tagline, lang)}</p>
          </div>
        </div>

        {mfaToken ? (
          <MfaStepForm
            t={t}
            mfaCode={mfaCode}
            setMfaCode={setMfaCode}
            mfaSuggested={mfaSuggested}
            mfaSetup={mfaSetup}
            mfaSetupLoading={mfaSetupLoading}
            mfaDismiss={mfaDismiss}
            setMfaDismiss={setMfaDismiss}
            hasPasskeys={mfaHasPasskeys}
            hasTotp={mfaHasTotp}
            submitting={submitting}
            onSubmit={handleMfaSubmit}
            onPasskeyVerify={handlePasskeyMfaVerify}
            onSkip={handleMfaSkip}
            onCancel={resetMfaFlow}
          />
        ) : (
          <>
            <form onSubmit={handleSubmit} className="space-y-5">
              <Field label={t('login.username')}>
                <input value={username} onChange={(event) => setUsername(event.target.value)} required autoComplete="username" autoCapitalize="none" className={cn(INPUT_CLASS, 'min-h-12')} />
              </Field>
              <Field label={t('login.password')}>
                <PasswordInput value={password} onChange={(event) => setPassword(event.target.value)} required autoComplete="current-password" className="min-h-12" />
              </Field>
              <button type="submit" disabled={submitting} className="btn-puffy min-h-14 w-full px-4 text-lg disabled:opacity-60">{t(submitting ? 'login.submitting' : 'login.submit_btn')}</button>
            </form>
            <LoginAlternativeMethods nextPath={getSafeNextUrl()} disabled={submitting} onSignedIn={handleAlternativeSignedIn} />
          </>
        )}

        <div className="mt-5 flex flex-wrap items-center justify-center gap-x-3 border-t border-pastel-blue/30 pt-3 dark:border-dream-border">
          <button type="button" onClick={() => setRecoveryHelpOpen(true)} className={cn(footerLink, 'w-full justify-center')}><LifeBuoy size={17} aria-hidden="true" /> {t('login.recovery_help_link')}</button>
          <button type="button" onClick={() => setAboutOpen(true)} className={footerLink}><Info size={16} aria-hidden="true" /> {t('about.link')}</button>
          <Link href="/support" className={footerLink}><Heart size={16} aria-hidden="true" /> {t('nav.support')}</Link>
          <Link href="/contributors" className={footerLink}><Award size={16} aria-hidden="true" /> {t('nav.contributors')}</Link>
        </div>
      </main>

      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
      <LoginRecoveryHelpModal open={recoveryHelpOpen} onClose={() => setRecoveryHelpOpen(false)} />
      <RecoveryCodesModal
        open={Boolean(recoveryCodes)}
        codes={recoveryCodes || []}
        confirmLabel={t('mfa.recovery_continue_dashboard')}
        onClose={completeRecoveryView}
      />
    </div>
  )
}

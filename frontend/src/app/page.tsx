'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Root home page redirecting authenticated users to their destination and rendering login controls.
 * JA: 認証済みユーザーを遷移先へ誘導し、未認証ユーザーにログインフォームを表示するルートページ。
 */
import { useState } from 'react'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { Award, DoorOpen, Eye, EyeOff, Heart, Info, LifeBuoy } from 'lucide-react'
import LoginAlternativeMethods from '@/components/auth/LoginAlternativeMethods'
import LoginRecoveryHelpModal from '@/components/auth/LoginRecoveryHelpModal'
import MfaStepForm from '@/components/auth/MfaStepForm'
import { getSafeNextUrl, useLoginAuth } from '@/components/auth/useLoginAuth'
import AboutAppModal from '@/components/about/AboutAppModal'
import LanguageSelector from '@/components/LanguageSelector'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import ThemeToggle from '@/components/ThemeToggle'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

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
    showPassword,
    setShowPassword,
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

  if (!mounted || isLoading || (Boolean(user) && !recoveryCodes)) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
        <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
          <ThemeToggle />
          <LanguageSelector />
        </div>
        <div className="text-center">
          <div className="card-puffy p-4 rounded-3xl animate-bounce inline-block mb-4">
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="w-16 h-16 pointer-events-none drop-shadow-md object-contain" />
          </div>
          <p className="font-bold text-gray-500 dark:text-gray-400 text-sm tracking-wide flex items-center justify-center">
            <span>{t('common.splash_loading') || t('common.loading')}</span>
            <span className="inline-flex ml-0.5 text-pastel-pink font-black text-base" aria-hidden="true">
              <span className="loading-dot loading-dot--1">.</span>
              <span className="loading-dot loading-dot--2">.</span>
              <span className="loading-dot loading-dot--3">.</span>
            </span>
          </p>
        </div>
      </div>
    )
  }

  const isMfaSetupView = Boolean(mfaToken && (mfaSetup || mfaSetupLoading))

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-x-hidden py-6">
      <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
        <ThemeToggle />
        <LanguageSelector />
      </div>
      <div className="absolute top-20 left-20 w-64 h-64 bg-pastel-pink/30 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-20 right-20 w-80 h-80 bg-pastel-blue/30 rounded-full blur-3xl pointer-events-none" />

      <motion.div
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: 'easeOut' }}
        className={`relative z-10 w-full mx-4 transition-[max-width] duration-300 ${
          isMfaSetupView ? 'max-w-md md:max-w-3xl' : 'max-w-md'
        }`}
      >
        <div className={`card-puffy ${isMfaSetupView ? 'p-6 sm:p-8' : 'p-8 sm:p-10'}`}>
          {/* EN: Compact horizontal brand header during MFA setup so both QR and TOTP input stay visible side-by-side on desktop.
              JA: MFA セットアップ時はブランドヘッダーを PC 向けにコンパクト化し、QR コードと確認入力を画面内で一望できるようにする。 */}
          <div
            className={
              isMfaSetupView
                ? 'mb-5 flex flex-col items-center gap-2 text-center md:mb-6 md:flex-row md:items-center md:gap-4 md:border-b md:border-pastel-blue/20 md:pb-5 md:text-left dark:md:border-dream-border'
                : 'text-center mb-8'
            }
          >
            <div className={isMfaSetupView ? 'w-14 h-14 md:w-12 md:h-12 shrink-0' : 'w-20 h-20 mx-auto mb-4'}>
              <img src={appInfo.logo} alt={t('common.logo_alt')} className="h-full w-full object-contain" />
            </div>
            <div>
              <h1 className={`${isMfaSetupView ? 'text-2xl' : 'text-3xl'} font-black text-gray-800 dark:text-white`}>
                {appInfo.name}
              </h1>
              <p className={`text-gray-500 dark:text-gray-400 mt-1 ${isMfaSetupView ? 'text-xs sm:text-sm' : 'text-sm'}`}>
                {resolveLocalizedText(appInfo.tagline, lang)}
              </p>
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
                <div>
                  <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                    {t('login.username')}
                  </label>
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder={t('login.username_placeholder')}
                    required
                    autoComplete="username"
                    className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
                  />
                </div>
                <div>
                  <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                    {t('login.password')}
                  </label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      required
                      autoComplete="current-password"
                      className="w-full pl-4 pr-11 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((p) => !p)}
                      aria-label={showPassword ? t('login.hide_password') : t('login.show_password')}
                      title={showPassword ? t('login.hide_password') : t('login.show_password')}
                      className="absolute right-3 top-1/2 -translate-y-1/2 p-1.5 rounded-xl text-gray-400 hover:text-gray-700 dark:hover:text-white transition-colors"
                    >
                      {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                    </button>
                  </div>
                </div>

                <motion.button
                  type="submit"
                  disabled={submitting}
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-60 disabled:cursor-not-allowed"
                >
                  {submitting ? t('login.submitting') : (
                    <span className="inline-flex items-center justify-center gap-2">
                      <DoorOpen size={20} strokeWidth={2.5} />
                      {t('login.submit_btn')}
                    </span>
                  )}
                </motion.button>
              </form>
              <LoginAlternativeMethods
                nextPath={getSafeNextUrl()}
                disabled={submitting}
                onSignedIn={handleAlternativeSignedIn}
              />
            </>
          )}

          <div className="mt-4 text-center">
            <button
              type="button"
              onClick={() => setRecoveryHelpOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl px-2.5 py-1 text-xs font-bold text-gray-500 transition-colors hover:bg-pastel-blue/15 hover:text-blue-500 dark:text-gray-400 dark:hover:bg-dream-surface dark:hover:text-dream-neon-blue"
            >
              <LifeBuoy size={14} /> {t('login.recovery_help_link')}
            </button>
          </div>

          <div className="mt-4 pt-4 border-t border-pastel-blue/20 dark:border-dream-border flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-center">
            <button
              type="button"
              onClick={() => setAboutOpen(true)}
              className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-500 dark:text-gray-400 hover:text-blue-500 dark:hover:text-dream-neon-blue transition-colors"
            >
              <Info size={14} /> {t('about.link')}
            </button>
            <Link
              href="/support"
              className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-500 dark:text-gray-400 hover:text-pink-500 dark:hover:text-dream-neon-pink transition-colors"
            >
              <Heart size={14} /> {t('nav.support')}
            </Link>
            <Link
              href="/contributors"
              className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-500 dark:text-gray-400 hover:text-blue-500 dark:hover:text-dream-neon-blue transition-colors"
            >
              <Award size={14} /> {t('nav.contributors')}
            </Link>
          </div>
        </div>
      </motion.div>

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

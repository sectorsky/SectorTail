'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Two-factor authentication (TOTP) step form extracted from login view.
 * JA: ログイン画面から分離された 2 要素認証 (TOTP) 第 2 段階認証フォームコンポーネント。
 */
import { KeyRound } from 'lucide-react'
import { motion } from 'framer-motion'
import LoadingSpinner from '@/components/LoadingSpinner'
import MfaQrSecretBox from '@/components/security/MfaQrSecretBox'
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
 * EN: Renders TOTP challenge input or responsive two-column initial QR/secret setup on desktop.
 * JA: TOTP コード確認画面、またはデスクトップ向け 2 カラム構成の初回 MFA セットアップフォームを描画する。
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

  const codeFieldBlock = (
    <div>
      <label className="mb-2 block text-sm font-bold text-gray-600 dark:text-gray-300">
        {t('mfa.code_label')}
      </label>
      <input
        type="text"
        inputMode={isSetupMode ? 'numeric' : 'text'}
        maxLength={16}
        autoComplete="one-time-code"
        value={mfaCode}
        onChange={(e) => setMfaCode(e.target.value)}
        placeholder={isSetupMode ? t('mfa.code_placeholder') : t('mfa.code_or_recovery_placeholder')}
        required
        className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white/80 px-4 py-3 text-center text-lg font-semibold tracking-[0.25em] text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white dark:focus:border-dream-neon-blue"
      />
    </div>
  )

  const actionButtonsBlock = (
    <>
      <motion.button
        type="submit"
        disabled={submitting || mfaSetupLoading}
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        className="w-full btn-puffy py-3.5 text-base font-black text-gray-700 rounded-2xl disabled:opacity-60 disabled:cursor-not-allowed"
      >
        {submitting ? t('mfa.verifying') : t('mfa.verify_btn')}
      </motion.button>
      {mfaSuggested && (
        <label className="flex cursor-pointer items-center gap-2 rounded-xl border border-pastel-blue/30 px-3 py-2 text-xs font-bold text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-300">
          <input
            type="checkbox"
            checked={mfaDismiss}
            onChange={(e) => setMfaDismiss(e.target.checked)}
            className="h-4 w-4 accent-pastel-blue"
          />
          {t('mfa.setup_dont_show_again')}
        </label>
      )}
      {mfaSuggested && (
        <button
          type="button"
          onClick={onSkip}
          disabled={submitting}
          className="w-full rounded-2xl border-2 border-pastel-blue/40 py-2.5 text-sm font-bold text-gray-500 transition-colors hover:bg-pastel-blue/10 disabled:opacity-50 disabled:cursor-not-allowed dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-surface"
        >
          {t('mfa.setup_skip_btn')}
        </button>
      )}
      <button
        type="button"
        onClick={onCancel}
        className="w-full py-1 text-xs font-bold text-gray-400 transition-colors hover:text-gray-600 dark:hover:text-gray-200"
      >
        {t('mfa.back_to_login')}
      </button>
    </>
  )

  if (isSetupMode) {
    return (
      <form onSubmit={onSubmit} className="grid grid-cols-1 gap-6 md:grid-cols-12 md:items-start">
        <div className="md:col-span-6">
          {mfaSetupLoading ? (
            <div className="flex min-h-[260px] items-center justify-center rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-6 dark:border-dream-border dark:bg-dream-bg/60">
              <LoadingSpinner size="sm" message={t('common.loading')} />
            </div>
          ) : mfaSetup ? (
            <MfaQrSecretBox uri={mfaSetup.uri} secret={mfaSetup.secret} t={t} />
          ) : null}
        </div>
        <div className="flex flex-col space-y-4 md:col-span-6 md:pt-1">
          <div className="space-y-1.5">
            <p className="text-base font-black text-gray-800 dark:text-white">{headerTitle}</p>
            <p className="text-xs leading-relaxed text-gray-500 dark:text-gray-300">{headerDesc}</p>
          </div>
          {codeFieldBlock}
          {actionButtonsBlock}
        </div>
      </form>
    )
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <div>
        <p className="mb-2 text-sm font-bold text-gray-600 dark:text-gray-300">{headerTitle}</p>
        <p className="mb-3 text-xs text-gray-400">
          {hasTotp ? headerDesc : t('auth.passkey.second_factor_only_desc')}
        </p>
        {canPasskey && (
          <button
            type="button"
            onClick={onPasskeyVerify}
            disabled={submitting}
            className="mb-4 w-full btn-puffy btn-puffy-green py-3 px-4 rounded-2xl text-sm font-black text-gray-700 dark:text-gray-900 flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <KeyRound size={17} />
            <span>{submitting ? t('mfa.verifying') : t('auth.passkey.verify_second_factor_btn')}</span>
          </button>
        )}
        {hasTotp && codeFieldBlock}
      </div>
      {hasTotp ? (
        actionButtonsBlock
      ) : (
        <button
          type="button"
          onClick={onCancel}
          className="w-full py-1 text-xs font-bold text-gray-400 transition-colors hover:text-gray-600 dark:hover:text-gray-200"
        >
          {t('mfa.back_to_login')}
        </button>
      )}
    </form>
  )
}

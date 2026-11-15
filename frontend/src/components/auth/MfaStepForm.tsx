'use client'

/**
 * EN: Two-factor authentication (TOTP) step form extracted from login view.
 * JA: ログイン画面から分離された 2 要素認証 (TOTP) 第 2 段階認証フォームコンポーネント。
 */
import { motion } from 'framer-motion'
import QrCode from '@/components/security/QrCode'

interface MfaStepFormProps {
  t: (key: string, params?: Record<string, string | number>) => string
  mfaCode: string
  setMfaCode: (val: string) => void
  mfaSuggested: boolean
  mfaSetup: { uri: string; secret: string } | null
  mfaSetupLoading: boolean
  mfaDismiss: boolean
  setMfaDismiss: (val: boolean) => void
  submitting: boolean
  onSubmit: (e: React.FormEvent) => void
  onSkip: () => void
  onCancel: () => void
}

export default function MfaStepForm({
  t,
  mfaCode,
  setMfaCode,
  mfaSuggested,
  mfaSetup,
  mfaSetupLoading,
  mfaDismiss,
  setMfaDismiss,
  submitting,
  onSubmit,
  onSkip,
  onCancel,
}: MfaStepFormProps) {
  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <div>
        <p className="mb-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          {t(
            mfaSuggested
              ? 'mfa.setup_suggested_title'
              : mfaSetup || mfaSetupLoading
              ? 'mfa.setup_title'
              : 'mfa.code_title'
          )}
        </p>
        <p className="mb-3 text-xs text-gray-400">
          {t(
            mfaSuggested
              ? 'mfa.setup_suggested_desc'
              : mfaSetup || mfaSetupLoading
              ? 'mfa.setup_desc'
              : 'mfa.code_or_recovery_desc'
          )}
        </p>
        {mfaSetupLoading && (
          <p className="mb-3 text-xs text-gray-400">{t('common.loading')}</p>
        )}
        {mfaSetup && (
          <div className="mb-4 space-y-2 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('mfa.setup_qr_label')}
            </p>
            <div className="flex justify-center py-1">
              <QrCode value={mfaSetup.uri} />
            </div>
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('mfa.setup_secret_label')}
            </p>
            <p className="break-all font-mono text-sm font-black tracking-widest text-gray-800 dark:text-white">
              {mfaSetup.secret}
            </p>
            <p className="break-all font-mono text-[10px] text-gray-400">
              {mfaSetup.uri}
            </p>
            <p className="text-[11px] font-bold text-amber-500">
              {t('mfa.save_hint')}
            </p>
          </div>
        )}
        <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
          {t('mfa.code_label')}
        </label>
        <input
          type="text"
          inputMode={mfaSetup || mfaSetupLoading ? 'numeric' : 'text'}
          maxLength={16}
          autoComplete="one-time-code"
          value={mfaCode}
          onChange={(e) => setMfaCode(e.target.value)}
          placeholder={
            mfaSetup || mfaSetupLoading
              ? t('mfa.code_placeholder')
              : t('mfa.code_or_recovery_placeholder')
          }
          required
          className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue font-semibold tracking-[0.25em] text-center text-lg"
        />
      </div>
      <motion.button
        type="submit"
        disabled={submitting || mfaSetupLoading}
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-70 disabled:cursor-not-allowed"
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
          className="w-full rounded-2xl border-2 border-pastel-blue/40 py-3 text-sm font-bold text-gray-500 hover:bg-pastel-blue/10 disabled:opacity-60 dark:border-dream-border dark:text-gray-300"
        >
          {t('mfa.setup_skip_btn')}
        </button>
      )}
      <button
        type="button"
        onClick={onCancel}
        className="w-full text-xs font-bold text-gray-400 hover:text-gray-600"
      >
        {t('mfa.back_to_login')}
      </button>
    </form>
  )
}


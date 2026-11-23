'use client'

/**
 * EN: Two-factor authentication (TOTP) step form extracted from login view.
 * JA: ログイン画面から分離された 2 要素認証 (TOTP) 第 2 段階認証フォームコンポーネント。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { Check, ChevronDown, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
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

async function copySecretSafe(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to textarea copy when clipboard API is blocked on HTTP origins.
    // JA: HTTP 経由等でクリップボード API が無効な環境ではフォールバックコピーを実行。
  }
  try {
    if (typeof document === 'undefined') return false
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', 'true')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

/**
 * EN: Renders TOTP challenge input, optional initial QR/secret setup, copy helper, and collapsible URI.
 * JA: TOTP コード入力、初回セットアップ時の QR・秘密鍵コピー導線、および折りたたみ式 URI を描画。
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
  submitting,
  onSubmit,
  onSkip,
  onCancel,
}: MfaStepFormProps) {
  const [copiedSecret, setCopiedSecret] = useState(false)
  const [showOtpUri, setShowOtpUri] = useState(false)

  const handleCopySecret = async () => {
    if (!mfaSetup?.secret) return
    const ok = await copySecretSafe(mfaSetup.secret)
    if (ok) {
      setCopiedSecret(true)
      toast.success(t('mfa.secret_copied'))
      window.setTimeout(() => setCopiedSecret(false), 1800)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <div>
        <p className="mb-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          {t(
            mfaSuggested
              ? 'mfa.setup_suggested_title'
              : mfaSetup || mfaSetupLoading
                ? 'mfa.setup_title'
                : 'mfa.code_title',
          )}
        </p>
        <p className="mb-3 text-xs text-gray-400">
          {t(
            mfaSuggested
              ? 'mfa.setup_suggested_desc'
              : mfaSetup || mfaSetupLoading
                ? 'mfa.setup_desc'
                : 'mfa.code_or_recovery_desc',
          )}
        </p>
        {mfaSetupLoading && (
          <div className="mb-3">
            <LoadingSpinner size="sm" message={t('common.loading')} />
          </div>
        )}
        {mfaSetup && (
          <div className="mb-4 space-y-2.5 rounded-2xl bg-pastel-blue/10 p-4 dark:bg-dream-surface">
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('mfa.setup_qr_label')}
            </p>
            <div className="flex justify-center py-1">
              <QrCode value={mfaSetup.uri} />
            </div>
            <p className="text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('mfa.setup_secret_label')}
            </p>
            <div className="flex items-center justify-between gap-2 rounded-xl bg-white/80 dark:bg-dream-bg/70 px-3 py-2 border border-pastel-blue/30 dark:border-dream-border">
              <p className="break-all select-all font-mono text-sm font-black tracking-widest text-gray-800 dark:text-white">
                {mfaSetup.secret}
              </p>
              <button
                type="button"
                onClick={() => void handleCopySecret()}
                aria-label={t('mfa.copy_secret')}
                className="flex-shrink-0 inline-flex items-center gap-1 rounded-lg border border-pastel-blue/40 dark:border-dream-border px-2 py-1 text-[11px] font-bold text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/15"
              >
                {copiedSecret ? <Check size={12} className="text-emerald-500" /> : <Copy size={12} />}
                <span>{copiedSecret ? t('common.copied') : t('mfa.copy_secret')}</span>
              </button>
            </div>
            <div>
              <button
                type="button"
                onClick={() => setShowOtpUri(prev => !prev)}
                className="inline-flex items-center gap-1 text-[11px] font-bold text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              >
                <span>{t('mfa.show_otpauth_uri')}</span>
                <ChevronDown size={12} className={`transition-transform ${showOtpUri ? 'rotate-180' : ''}`} />
              </button>
              {showOtpUri && (
                <p className="mt-1.5 break-all select-all font-mono text-[10px] text-gray-500 dark:text-gray-400 rounded-lg bg-white/60 dark:bg-dream-bg/60 p-2">
                  {mfaSetup.uri}
                </p>
              )}
            </div>
            <p className="text-[11px] font-bold text-amber-500">{t('mfa.save_hint')}</p>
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
          onChange={e => setMfaCode(e.target.value)}
          placeholder={
            mfaSetup || mfaSetupLoading ? t('mfa.code_placeholder') : t('mfa.code_or_recovery_placeholder')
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
            onChange={e => setMfaDismiss(e.target.checked)}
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
      <button type="button" onClick={onCancel} className="w-full text-xs font-bold text-gray-400 hover:text-gray-600">
        {t('mfa.back_to_login')}
      </button>
    </form>
  )
}

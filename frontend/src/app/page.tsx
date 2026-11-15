'use client';

/**
 * EN: Root home page redirecting authenticated users to servers and unauthenticated visitors to login.
 * JA: 認証済みユーザーをサーバー一覧へ、未認証ユーザーをログイン画面へ誘導するルートホームページ。
 */

import { useState, useEffect, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { authApi, setAuthCookie } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import MfaStepForm from '@/components/auth/MfaStepForm'
import RecoveryCodesModal from '@/components/security/RecoveryCodesModal'
import LanguageSelector from '@/components/LanguageSelector'
import { DoorOpen, Info } from 'lucide-react'
import AboutAppModal from '@/components/about/AboutAppModal'
import ThemeToggle from '@/components/ThemeToggle'
import { appInfo, resolveLocalizedText } from '@/lib/appInfo'

export default function LoginPage() {
  const { login, loginWithMfa, user, isLoading } = useAuth()
  const { t, lang, applyLang, availableLanguages } = useI18n()
  const router = useRouter()
  // EN: Stabilize router reference with useRef to prevent redundant re-renders.
  // JA: レンダリングごとの再生成による不要な副作用を防ぐため router を ref で安定化。
  const routerRef = useRef(router)
  useEffect(() => { routerRef.current = router }, [router])
  useEffect(() => {
    if (user?.language_preference && availableLanguages.some(item => item.code === user.language_preference)) {
      applyLang(user.language_preference)
    }
  }, [user, availableLanguages, applyLang])

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [mfaToken, setMfaToken] = useState<string | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaSetup, setMfaSetup] = useState<{ uri: string; secret: string } | null>(null)
  const [mfaSetupLoading, setMfaSetupLoading] = useState(false)
  const [mfaSuggested, setMfaSuggested] = useState(false)
  const [mfaDismiss, setMfaDismiss] = useState(false)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [aboutOpen, setAboutOpen] = useState(false)

  useEffect(() => { setMounted(true) }, [])

  // EN: Monitor auth state changes and redirect authenticated users to the dashboard.
  // JA: 認証状態の変化を監視し、ログイン済みユーザーをダッシュボードへ遷移。
  useEffect(() => {
    if (!mounted) return
    if (!isLoading && user) {
      window.location.replace('/dashboard')
    }
  }, [mounted, user, isLoading])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await login(username, password)
      toast.success(t('login.success'))
      window.location.replace('/dashboard')
    } catch (e: any) {
      // EN: Handle MFA challenges (verification required, initial bootstrap, or optional prompt).
      // JA: MFAチャレンジの処理（コード検証、初期セットアップ、または任意設定の案内）。
      if (e?.code === 'MFA_REQUIRED' || e?.code === 'MFA_SETUP_REQUIRED' || e?.code === 'MFA_SUGGESTED') {
        setMfaToken(e.mfaToken)
        setMfaSuggested(e.code === 'MFA_SUGGESTED')
        setMfaDismiss(false)
        if (e.code === 'MFA_SETUP_REQUIRED' || e.code === 'MFA_SUGGESTED') {
          setMfaSetupLoading(true)
          try {
            const res = await authApi.mfaBootstrap(e.mfaToken)
            setMfaSetup(res.data)
          } catch (be: any) {
            toast.error(extractErrorMessage(be, t('mfa.setup_load_error'), t))
            setMfaToken(null)
            setMfaSuggested(false)
            setMfaDismiss(false)
          } finally {
            setMfaSetupLoading(false)
          }
        }
        setSubmitting(false)
        return
      }
      // EN: Detect network connectivity failure and present actionable network error feedback.
      // JA: ネットワーク障害を検知し、状況に応じた接続エラーメッセージを表示。
      const isNetworkError =
        e?.code === 'ERR_NETWORK' ||
        e?.message === 'Network Error' ||
        e?.name === 'TypeError' ||
        (!e?.response && Boolean(e?.request))
      const fallbackMsg = isNetworkError ? t('login.network_error') : t('login.error')
      toast.error(extractErrorMessage(e, fallbackMsg, t))
    } finally {
      setSubmitting(false)
    }
  }

  // EN: Submit secondary MFA verification code and proceed to dashboard upon success.
  // JA: MFA確認コードを送信し、検証成功時にダッシュボードへ遷移。
  const handleMfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!mfaToken) return
    setSubmitting(true)
    try {
      if (mfaDismiss) {
        try { await authApi.mfaDismiss(mfaToken) } catch {}
      }
      const res = await loginWithMfa(mfaToken, mfaCode, { deferSetUser: true })
      toast.success(t('login.success'))
      if (Array.isArray(res?.recovery_codes) && res.recovery_codes.length > 0) {
        setRecoveryCodes(res.recovery_codes)
        return
      }
      window.location.replace('/dashboard')
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('mfa.invalid_code'), t))
    } finally {
      setSubmitting(false)
    }
  }

  // EN: Skip optional MFA enrollment and finalize user session.
  // JA: 任意のMFA登録案内をスキップしてログインセッションを確立。
  const handleMfaSkip = async () => {
    if (!mfaToken || submitting) return
    setSubmitting(true)
    try {
      if (mfaDismiss) {
        try { await authApi.mfaDismiss(mfaToken) } catch {}
      }
      const res = await authApi.mfaSkip(mfaToken)
      setAuthCookie(res.data.access_token)
      toast.success(t('login.success'))
      window.location.replace('/dashboard')
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('login.error'), t))
      setSubmitting(false)
    }
  }

  if (!mounted || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
        <div className="absolute right-4 top-4 z-20 flex items-center gap-2">
          <ThemeToggle />
          <LanguageSelector />
        </div>
        <div className="text-center">
          {/*
            EN: Application logo container styled with puffy card visuals for light and dark themes.
            JA: ライト・ダーク両テーマに適応するパフィカード視覚表現のアニメーションロゴコンテナ。
          */}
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

  if (user) return null

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark relative overflow-hidden">
      {/*
        EN: Language selector and theme toggle located in the top-right corner.
        JA: 画面右上に配置された言語セレクターおよびテーマ切り替えボタン。
      */}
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
        className="relative z-10 w-full max-w-md mx-4"
      >
        <div className="card-puffy p-10">
          <div className="text-center mb-8">
            <div className="w-20 h-20 mx-auto mb-4">
              <img src={appInfo.logo} alt={t('common.logo_alt')} className="h-full w-full object-contain" />
            </div>
            <h1 className="text-3xl font-black text-gray-800 dark:text-white">
              {appInfo.name}
            </h1>
            <p className="text-gray-500 dark:text-gray-400 text-sm mt-1">
              {resolveLocalizedText(appInfo.tagline, lang)}
            </p>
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
              submitting={submitting}
              onSubmit={handleMfaSubmit}
              onSkip={handleMfaSkip}
              onCancel={() => {
                setMfaToken(null)
                setMfaCode('')
                setMfaSetup(null)
                setMfaSuggested(false)
                setMfaDismiss(false)
              }}
            />
          ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-bold text-gray-600 dark:text-gray-300 mb-2">
                {t('login.username')}
              </label>
              <input
                type="text"
                value={username}
                onChange={e => setUsername(e.target.value)}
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
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                autoComplete="current-password"
                className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/50 bg-white/80 text-gray-800 dark:bg-dream-surface dark:border-dream-border dark:text-white focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue font-semibold transition-colors"
              />
            </div>

            <motion.button
              type="submit"
              disabled={submitting}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="w-full btn-puffy py-4 text-lg text-gray-700 font-black rounded-2xl disabled:opacity-70 disabled:cursor-not-allowed"
            >
              {submitting
                ? t('login.submitting')
                : (
                  <span className="inline-flex items-center justify-center gap-2">
                    <DoorOpen size={20} strokeWidth={2.5} />
                    {t('login.submit_btn')}
                  </span>
                )}
            </motion.button>
          </form>
          )}

          <div className="mt-6 pt-4 border-t border-pastel-blue/20 dark:border-dream-border text-center">
            <button
              type="button"
              onClick={() => setAboutOpen(true)}
              className="inline-flex items-center gap-1.5 text-sm font-bold text-gray-500 dark:text-gray-400 hover:text-blue-500 dark:hover:text-dream-neon-blue transition-colors"
            >
              <Info size={14} />
              {t('about.link')}
            </button>
          </div>
        </div>
      </motion.div>
      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />

      {/* EN: One-time backup recovery codes modal shown after mandatory login-time MFA enrollment.
          JA: ログイン時初回 MFA 登録完了直後に一度だけ表示されるバックアップリカバリーコードモーダル。 */}
      <RecoveryCodesModal
        open={Boolean(recoveryCodes)}
        codes={recoveryCodes || []}
        confirmLabel={t('mfa.recovery_continue_dashboard')}
        onClose={() => {
          setRecoveryCodes(null)
          window.location.replace('/dashboard')
        }}
      />
    </div>
  )
}

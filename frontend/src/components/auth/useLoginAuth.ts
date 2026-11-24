'use client'

/**
 * EN: Custom authentication hook managing password sign-in, MFA setup bootstrap, and TOTP verification flow.
 * JA: パスワード認証、初回 MFA セットアップ取得、TOTP 確認およびスキップ処理を担うログイン画面用カスタムフック。
 */

import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { authApi, setAuthCookie } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Read `?next=` query parameter and restrict redirect targets strictly to internal relative paths.
 * JA: `?next=` クエリを読み取り、オープンリダイレクトを防止するため内部相対パスのみを許可する。
 */
export function getSafeNextUrl(): string {
  if (typeof window === 'undefined') return '/dashboard'
  const raw = new URLSearchParams(window.location.search).get('next') || ''
  if (raw.startsWith('/') && !raw.startsWith('//') && raw !== '/') return raw
  return '/dashboard'
}

/**
 * EN: Manage login credentials, two-factor authentication state, and post-login navigation.
 * JA: ログイン入力状態、2 要素認証チャレンジ、および認証後の安全なリダイレクト遷移を管理する。
 */
export function useLoginAuth() {
  const { login, loginWithMfa, user, isLoading } = useAuth()
  const { t, lang, applyLang, availableLanguages } = useI18n()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [mounted, setMounted] = useState(false)
  const [mfaToken, setMfaToken] = useState<string | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaSetup, setMfaSetup] = useState<{ uri: string; secret: string } | null>(null)
  const [mfaSetupLoading, setMfaSetupLoading] = useState(false)
  const [mfaSuggested, setMfaSuggested] = useState(false)
  const [mfaDismiss, setMfaDismiss] = useState(false)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)

  useEffect(() => {
    if (user?.language_preference && availableLanguages.some((item) => item.code === user.language_preference)) {
      applyLang(user.language_preference)
    }
  }, [user, availableLanguages, applyLang])

  useEffect(() => {
    const timer = window.setTimeout(() => setMounted(true), 0)
    return () => window.clearTimeout(timer)
  }, [])

  useEffect(() => {
    if (!mounted) return
    if (!isLoading && user) {
      window.location.replace(getSafeNextUrl())
    }
  }, [mounted, user, isLoading])

  const resetMfaFlow = () => {
    setMfaToken(null)
    setMfaCode('')
    setMfaSetup(null)
    setMfaSuggested(false)
    setMfaDismiss(false)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      await login(username, password)
      toast.success(t('login.success'))
      window.location.replace(getSafeNextUrl())
    } catch (err: any) {
      if (err?.code === 'MFA_REQUIRED' || err?.code === 'MFA_SETUP_REQUIRED' || err?.code === 'MFA_SUGGESTED') {
        setMfaToken(err.mfaToken)
        setMfaSuggested(err.code === 'MFA_SUGGESTED')
        setMfaDismiss(false)
        if (err.code === 'MFA_SETUP_REQUIRED' || err.code === 'MFA_SUGGESTED') {
          setMfaSetupLoading(true)
          try {
            const res = await authApi.mfaBootstrap(err.mfaToken)
            setMfaSetup(res.data)
          } catch (be: unknown) {
            toast.error(extractErrorMessage(be, t('mfa.setup_load_error'), t))
            resetMfaFlow()
          } finally {
            setMfaSetupLoading(false)
          }
        }
        setSubmitting(false)
        return
      }
      const isNetworkError =
        err?.code === 'ERR_NETWORK' ||
        err?.message === 'Network Error' ||
        err?.name === 'TypeError' ||
        (!err?.response && Boolean(err?.request))
      toast.error(extractErrorMessage(err, isNetworkError ? t('login.network_error') : t('login.error'), t))
    } finally {
      setSubmitting(false)
    }
  }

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
      window.location.replace(getSafeNextUrl())
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('mfa.invalid_code'), t))
    } finally {
      setSubmitting(false)
    }
  }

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
      window.location.replace(getSafeNextUrl())
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('login.error'), t))
      setSubmitting(false)
    }
  }

  const completeRecoveryView = () => {
    setRecoveryCodes(null)
    window.location.replace(getSafeNextUrl())
  }

  return {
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
    recoveryCodes,
    handleSubmit,
    handleMfaSubmit,
    handleMfaSkip,
    resetMfaFlow,
    completeRecoveryView,
  }
}

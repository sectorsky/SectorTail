'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom authentication hook managing password sign-in, MFA setup bootstrap, and TOTP verification flow.
 * JA: パスワード認証、初回 MFA セットアップ取得、TOTP 確認およびスキップ処理を担うログイン画面用カスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
import { useAuth, type AuthUser } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { authApi } from '@/lib/api'
import { passkeysApi } from '@/lib/api/passkeys'
import { extractErrorMessage } from '@/lib/utils'
import { getPasskeyAssertion } from '@/lib/webauthnClient'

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
  const { login, loginWithMfa, skipMfa, refreshUser, user, isLoading, setUser } = useAuth()
  const { t, lang, applyLang, availableLanguages } = useI18n()
  const router = useRouter()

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
  const [mfaHasPasskeys, setMfaHasPasskeys] = useState(false)
  const [mfaHasTotp, setMfaHasTotp] = useState(true)
  const [ssoNextPath, setSsoNextPath] = useState<string | null>(null)
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [postLoginTarget, setPostLoginTarget] = useState<string | null>(null)
  const pendingAuthUserRef = useRef<AuthUser | null>(null)
  const navigatingRef = useRef(false)

  const resolvePostLoginUrl = useCallback(
    (targetUser?: AuthUser | null) =>
      targetUser?.must_change_password ? '/security' : (ssoNextPath || getSafeNextUrl()),
    [ssoNextPath],
  )

  // EN: Guard against duplicate post-login transitions across handlers and auth-state effects.
  // JA: ハンドラ側と認証状態監視側の双方から同じ遷移先へのリダイレクトが多重実行されるのを防ぐ。
  const navigateToDestination = useCallback(
    (dest: string) => {
      if (navigatingRef.current) return
      navigatingRef.current = true
      router.replace(dest)
    },
    [router],
  )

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
    if (!mounted || isLoading || !user || recoveryCodes) return
    navigateToDestination(user.must_change_password ? '/security' : getSafeNextUrl())
  }, [mounted, user, isLoading, recoveryCodes, navigateToDestination])

  const resetMfaFlow = useCallback(() => {
    setMfaToken(null)
    setMfaCode('')
    setMfaSetup(null)
    setMfaSuggested(false)
    setMfaDismiss(false)
    setMfaHasPasskeys(false)
    setMfaHasTotp(true)
    setSsoNextPath(null)
  }, [])

  // EN: Hydrate pending local MFA continuation state when returning from external SSO callback.
  // JA: 外部 SSO コールバック後にローカル MFA 継続が必要な場合、保存されたペンディング状態を復元する。
  useEffect(() => {
    if (typeof window === 'undefined') return
    const raw = window.sessionStorage.getItem('st_sso_mfa_pending')
    if (!raw) return
    window.sessionStorage.removeItem('st_sso_mfa_pending')
    try {
      const parsed = JSON.parse(raw)
      if (!parsed?.token) return
      setMfaToken(String(parsed.token))
      setMfaSuggested(parsed.mode === 'MFA_SUGGESTED')
      setMfaHasPasskeys(Boolean(parsed.hasPasskeys))
      setMfaHasTotp(parsed.hasTotp !== false)
      if (typeof parsed.nextPath === 'string' && parsed.nextPath.startsWith('/') && !parsed.nextPath.startsWith('//')) {
        setSsoNextPath(parsed.nextPath)
      }
      if (parsed.mode === 'MFA_SETUP_REQUIRED' || parsed.mode === 'MFA_SUGGESTED') {
        setMfaSetupLoading(true)
        authApi
          .mfaBootstrap(String(parsed.token))
          .then((res) => setMfaSetup(res.data))
          .catch((be: unknown) => {
            toast.error(extractErrorMessage(be, t('mfa.setup_load_error'), t))
            resetMfaFlow()
          })
          .finally(() => setMfaSetupLoading(false))
      }
    } catch {
      // EN: Ignore malformed transient SSO MFA state stored in sessionStorage.
      // JA: sessionStorage 内の不正な一時 SSO MFA ステートは無視して通常フォームを維持する。
    }
  }, [resetMfaFlow, t])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const signedInUser = await login(username, password)
      toast.success(t('login.success'))
      navigateToDestination(resolvePostLoginUrl(signedInUser))
    } catch (err: any) {
      if (err?.code === 'MFA_REQUIRED' || err?.code === 'MFA_SETUP_REQUIRED' || err?.code === 'MFA_SUGGESTED') {
        setMfaToken(err.mfaToken)
        setMfaSuggested(err.code === 'MFA_SUGGESTED')
        setMfaDismiss(false)
        setMfaHasPasskeys(Boolean(err.hasPasskeys))
        setMfaHasTotp(err.hasTotp !== false)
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

  const handlePasskeyMfaVerify = async () => {
    if (!mfaToken || submitting) return
    setSubmitting(true)
    try {
      const optsRes = await passkeysApi.mfaOptions(mfaToken)
      const assertion = await getPasskeyAssertion(optsRes.data.options)
      await passkeysApi.mfaVerify(mfaToken, optsRes.data.challenge_id, assertion)
      const signedInUser = await refreshUser()
      toast.success(t('login.success'))
      navigateToDestination(resolvePostLoginUrl(signedInUser))
    } catch (err: any) {
      if (err?.name === 'NotAllowedError' || err?.message === 'WEBAUTHN_CANCELLED') {
        toast(t('auth.passkey.cancelled'))
      } else {
        toast.error(extractErrorMessage(err, t('auth.passkey.login_failed'), t))
      }
    } finally {
      setSubmitting(false)
    }
  }

  const handleAlternativeSignedIn = useCallback(
    (signedInUser: AuthUser) => {
      navigateToDestination(resolvePostLoginUrl(signedInUser))
    },
    [navigateToDestination, resolvePostLoginUrl],
  )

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
      const targetUrl = resolvePostLoginUrl(res.user)
      if (Array.isArray(res?.recovery_codes) && res.recovery_codes.length > 0) {
        pendingAuthUserRef.current = res.user ?? null
        setPostLoginTarget(targetUrl)
        setRecoveryCodes(res.recovery_codes)
        return
      }
      navigateToDestination(targetUrl)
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
      const signedInUser = await skipMfa(mfaToken, mfaDismiss)
      toast.success(t('login.success'))
      navigateToDestination(resolvePostLoginUrl(signedInUser))
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('login.error'), t))
      setSubmitting(false)
    }
  }

  const completeRecoveryView = () => {
    const dest = postLoginTarget || getSafeNextUrl()
    const deferredUser = pendingAuthUserRef.current
    pendingAuthUserRef.current = null
    setRecoveryCodes(null)
    setPostLoginTarget(null)
    if (deferredUser) {
      setUser(deferredUser)
    }
    navigateToDestination(dest)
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
  }
}

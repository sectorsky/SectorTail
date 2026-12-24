'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alternative sign-in panel offering Passkeys (WebAuthn) and configured external OIDC/OAuth2 SSO buttons.
 * JA: Passkeys (WebAuthn) ログインおよび有効化済み外部 OIDC/OAuth2 SSO プロバイダのサインインボタン群を提供するパネル。
 */

import { useEffect, useState } from 'react'
import { KeyRound, LogIn } from 'lucide-react'
import toast from 'react-hot-toast'
import { useAuth, type AuthUser } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { passkeysApi } from '@/lib/api/passkeys'
import { ssoApi, type SsoPublicProvider } from '@/lib/api/sso'
import { extractErrorMessage } from '@/lib/utils'
import { getPasskeyAssertion, isWebAuthnSupported } from '@/lib/webauthnClient'

interface LoginAlternativeMethodsProps {
  nextPath: string
  disabled?: boolean
  onSignedIn: (user: AuthUser) => void
}

/**
 * EN: Ways to sign in without a password: a passkey, or an account of another service set up by an administrator.
 * JA: パスワードを使わないログイン方法。パスキーと、管理者が設定した外部サービスのアカウントを使える。
 */
export default function LoginAlternativeMethods({
  nextPath,
  disabled = false,
  onSignedIn,
}: LoginAlternativeMethodsProps) {
  const { t } = useI18n()
  const { refreshUser } = useAuth()
  const [providers, setProviders] = useState<SsoPublicProvider[]>([])
  const [webAuthnReady, setWebAuthnReady] = useState(false)
  const [busyPasskey, setBusyPasskey] = useState(false)
  const [busySlug, setBusySlug] = useState<string | null>(null)

  useEffect(() => {
    setWebAuthnReady(isWebAuthnSupported())
    let active = true
    ssoApi
      .listPublicProviders()
      .then((res) => {
        if (active && Array.isArray(res.data)) {
          setProviders(res.data)
        }
      })
      .catch(() => {
        // EN: Keep alternative login hidden cleanly when SSO provider discovery is unreachable.
        // JA: SSO プロバイダ一覧取得に失敗した場合はエラー表示を出さず従来ログインのみを維持する。
      })
    return () => {
      active = false
    }
  }, [])

  if (!webAuthnReady && providers.length === 0) {
    return null
  }

  const handlePasskeyLogin = async () => {
    if (disabled || busyPasskey || busySlug) return
    setBusyPasskey(true)
    try {
      const optsRes = await passkeysApi.loginOptions()
      const assertion = await getPasskeyAssertion(optsRes.data.options)
      await passkeysApi.loginVerify(optsRes.data.challenge_id, assertion)
      const me = await refreshUser()
      if (!me) {
        toast.error(t('login.error'))
        return
      }
      toast.success(t('login.success'))
      onSignedIn(me)
    } catch (err: any) {
      if (err?.name === 'NotAllowedError' || err?.message === 'WEBAUTHN_CANCELLED') {
        toast(t('auth.passkey.cancelled'))
      } else {
        toast.error(extractErrorMessage(err, t('auth.passkey.login_failed'), t))
      }
    } finally {
      setBusyPasskey(false)
    }
  }

  const handleSsoLogin = async (slug: string) => {
    if (disabled || busyPasskey || busySlug) return
    setBusySlug(slug)
    try {
      const redirectUri = `${window.location.origin}/auth/sso/callback`
      const res = await ssoApi.authorize(slug, {
        redirect_uri: redirectUri,
        mode: 'login',
        next_path: nextPath,
      })
      window.location.assign(res.data.authorize_url)
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('auth.sso.authorize_failed'), t))
      setBusySlug(null)
    }
  }

  const anyBusy = disabled || busyPasskey || Boolean(busySlug)

  return (
    <div className="mt-5 space-y-2.5">
      <p className="text-center text-sm text-gray-600 dark:text-gray-300">{t('auth.sso.or_continue_with')}</p>
      {webAuthnReady && (
        <button type="button" onClick={handlePasskeyLogin} disabled={anyBusy} className="btn-plain flex min-h-12 w-full items-center justify-center gap-2 px-4 text-base disabled:opacity-50">
          <KeyRound size={18} aria-hidden="true" /> {t(busyPasskey ? 'auth.passkey.authenticating' : 'auth.passkey.login_btn')}
        </button>
      )}
      {providers.map((provider) => (
        <button key={provider.slug} type="button" onClick={() => handleSsoLogin(provider.slug)} disabled={anyBusy} className="btn-plain flex min-h-12 w-full items-center justify-center gap-2 px-4 text-base disabled:opacity-50">
          <LogIn size={18} aria-hidden="true" /> {busySlug === provider.slug ? t('auth.sso.redirecting') : t('auth.sso.sign_in_with', { provider: provider.display_name })}
        </button>
      ))}
    </div>
  )
}

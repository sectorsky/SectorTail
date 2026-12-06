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
 * EN: Renders discoverable passkey authentication and admin-configured SSO provider triggers.
 * JA: パスキー認証ボタンと管理者設定済み SSO プロバイダボタンを描画し、それぞれの認証フローを開始する。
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
    <div className="mt-5 space-y-3">
      <div className="flex items-center gap-3">
        <div className="h-px flex-1 bg-pastel-blue/25 dark:bg-dream-border" />
        <span className="text-xs font-bold text-gray-400 dark:text-gray-400">
          {t('auth.sso.or_continue_with')}
        </span>
        <div className="h-px flex-1 bg-pastel-blue/25 dark:bg-dream-border" />
      </div>

      {webAuthnReady && (
        <button
          type="button"
          onClick={handlePasskeyLogin}
          disabled={anyBusy}
          className="w-full btn-puffy btn-puffy-green py-3 px-4 rounded-2xl text-sm font-black text-gray-700 dark:text-gray-900 flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <KeyRound size={17} />
          <span>{busyPasskey ? t('auth.passkey.authenticating') : t('auth.passkey.login_btn')}</span>
        </button>
      )}

      {providers.length > 0 && (
        <div className="grid grid-cols-1 gap-2">
          {providers.map((provider) => (
            <button
              key={provider.slug}
              type="button"
              onClick={() => handleSsoLogin(provider.slug)}
              disabled={anyBusy}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface py-2.5 px-4 text-sm font-bold text-gray-700 dark:text-white shadow-soft hover:bg-pastel-blue/10 dark:hover:bg-dream-bg transition-all flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <LogIn size={16} className="text-blue-500 dark:text-dream-neon-blue" />
              <span>
                {busySlug === provider.slug
                  ? t('auth.sso.redirecting')
                  : t('auth.sso.sign_in_with', { provider: provider.display_name })}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

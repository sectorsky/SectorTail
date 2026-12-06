'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: OIDC / OAuth2 SSO login and account-link callback completion page (/auth/sso/callback).
 * JA: OIDC / OAuth2 ユーザーログインおよびアカウント連携用コールバック完了ページ (/auth/sso/callback)。
 */

import { Suspense, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { AlertCircle, ArrowLeft } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi } from '@/lib/api/sso'
import { extractErrorMessage } from '@/lib/utils'

function SsoCallbackInner() {
  const { t } = useI18n()
  const { refreshUser } = useAuth()
  const router = useRouter()
  const params = useSearchParams()
  const ranRef = useRef(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  useEffect(() => {
    if (ranRef.current) return
    ranRef.current = true

    const errParam = params.get('error')
    const errDesc = params.get('error_description')
    const code = params.get('code') || ''
    const state = params.get('state') || ''

    if (errParam) {
      setErrorMsg(errDesc ? `${errParam}: ${errDesc}` : errParam)
      return
    }
    if (!code || !state) {
      setErrorMsg(t('auth.sso.missing_callback_params'))
      return
    }

    ssoApi
      .exchange(code, state)
      .then(async (res) => {
        const data = res.data || {}
        if (data.mode === 'link') {
          toast.success(t('security.sso.link_success'))
          router.replace('/security')
          return
        }

        if (data.mfa_required || data.mfa_setup_required || data.mfa_setup_suggested) {
          try {
            window.sessionStorage.setItem(
              'st_sso_mfa_pending',
              JSON.stringify({
                token: data.mfa_token,
                mode: data.mfa_setup_required
                  ? 'MFA_SETUP_REQUIRED'
                  : data.mfa_setup_suggested
                    ? 'MFA_SUGGESTED'
                    : 'MFA_REQUIRED',
                hasTotp: data.has_totp !== false,
                hasPasskeys: Boolean(data.has_passkeys),
                nextPath: data.next_path || '/dashboard',
              }),
            )
          } catch {
            // EN: Ignore storage quota restriction when staging MFA continuation state.
            // JA: ストレージ容量制限等で保存できない場合もエラーにはせず継続する。
          }
          router.replace('/')
          return
        }

        const me = await refreshUser()
        toast.success(t('login.success'))
        const rawNext = typeof data.next_path === 'string' ? data.next_path : '/dashboard'
        const safeNext = rawNext.startsWith('/') && !rawNext.startsWith('//') && rawNext !== '/' ? rawNext : '/dashboard'
        router.replace(me?.must_change_password ? '/security' : safeNext)
      })
      .catch((err: unknown) => {
        setErrorMsg(extractErrorMessage(err, t('auth.sso.exchange_failed'), t))
      })
  }, [params, refreshUser, router, t])

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark p-4">
      <div className="card-puffy w-full max-w-md p-8 text-center space-y-4">
        {errorMsg ? (
          <>
            <AlertCircle size={36} className="mx-auto text-rose-500 dark:text-dream-neon-pink" />
            <h1 className="text-lg font-black text-gray-800 dark:text-white">{t('auth.sso.callback_error_title')}</h1>
            <p className="text-sm font-semibold text-gray-600 dark:text-gray-300 break-words">{errorMsg}</p>
            <div className="pt-2">
              <Link
                href="/"
                className="btn-puffy inline-flex items-center gap-2 px-5 py-2.5 text-sm font-black text-gray-700"
              >
                <ArrowLeft size={16} />
                <span>{t('mfa.back_to_login')}</span>
              </Link>
            </div>
          </>
        ) : (
          <LoadingSpinner size="md" message={t('auth.sso.completing')} />
        )}
      </div>
    </div>
  )
}

export default function SsoCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-gradient-light dark:bg-gradient-dark p-4">
          <LoadingSpinner size="md" />
        </div>
      }
    >
      <SsoCallbackInner />
    </Suspense>
  )
}

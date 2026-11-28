'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: OAuth callback handler page completing external authentication flows with opener fallback guidance.
 * JA: 外部 OAuth 認証フローを完了し、ポップアップ連携失敗時の手動入力フォールバック導線を備えたページ。
 */
import { Suspense, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

const OAUTH_RESULT_BRIDGE_KEY = 'sector-tail:oauth-result-bridge'

async function copyCodeSafe(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to textarea selection on non-HTTPS origins. JA: HTTP 環境向けフォールバックコピー。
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

function OAuthCallbackInner() {
  const params = useSearchParams()
  const { t } = useI18n()
  const code = params.get('code') || ''
  const state = params.get('state') || ''
  const error = params.get('error') || ''
  const errorDesc = params.get('error_description') || ''

  const [copied, setCopied] = useState(false)
  const [posted, setPosted] = useState(false)
  const [bridgeSaved, setBridgeSaved] = useState(false)
  const [hasOpener, setHasOpener] = useState(true)

  const status: 'success' | 'error' | 'pending' = useMemo(() => {
    if (error) return 'error'
    if (code) return 'success'
    return 'pending'
  }, [code, error])

  useEffect(() => {
    if (typeof window === 'undefined') return
    const payload = {
      source: 'sector-tail-oauth',
      type: error ? 'error' : 'success',
      code,
      state,
      error,
      error_description: errorDesc,
      ts: Date.now(),
    }

    let openerPresent = false
    let postedOnce = false
    let savedBridge = false

    const tryPost = () => {
      try {
        if (window.opener && !window.opener.closed) {
          openerPresent = true
          window.opener.postMessage(payload, window.location.origin)
          postedOnce = true
        }
      } catch {
        // EN: Ignore cross-origin opener errors. JA: クロスオリジン例外を無視。
      }
    }
    tryPost()

    try {
      window.localStorage.setItem(OAUTH_RESULT_BRIDGE_KEY, JSON.stringify(payload))
      savedBridge = true
    } catch {
      savedBridge = false
    }

    const syncTimer = window.setTimeout(() => {
      setHasOpener(openerPresent)
      setPosted(postedOnce)
      setBridgeSaved(savedBridge)
    }, 0)

    const retryTimer = window.setTimeout(() => {
      if (!postedOnce) {
        tryPost()
        if (postedOnce) setPosted(true)
      }
    }, 500)

    const closeTimer = window.setTimeout(() => {
      if (window.opener && !window.opener.closed) {
        try {
          window.close()
        } catch {
          // EN: Ignore popup close blocks. JA: 自動クローズ失敗は無視。
        }
      }
    }, 2500)

    const onUnload = () => {
      try {
        if (window.opener && !window.opener.closed) {
          window.opener.postMessage(payload, window.location.origin)
        }
      } catch {
        // EN: Best-effort cleanup notification. JA: クローズ時の最終通知。
      }
    }
    window.addEventListener('beforeunload', onUnload)

    return () => {
      window.clearTimeout(syncTimer)
      window.clearTimeout(retryTimer)
      window.clearTimeout(closeTimer)
      window.removeEventListener('beforeunload', onUnload)
    }
  }, [code, state, error, errorDesc])

  const handleCopyCode = async () => {
    const ok = await copyCodeSafe(code)
    if (ok) {
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-light p-4 font-sans dark:bg-gradient-dark sm:p-6">
      <div className="card-puffy w-full max-w-[520px] px-5 py-6 sm:px-7 sm:py-8">
        {status === 'success' && (
          <>
            <h1 className="m-0 text-[22px] font-black text-gray-800 dark:text-white">
              {t('oauth_callback.success_title')}
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-gray-500 dark:text-gray-300">
              {t('oauth_callback.success_description')}
              <br />
              {t('oauth_callback.manual_description')}
            </p>

            {!hasOpener && (
              <div className="mt-4 rounded-2xl border border-amber-300/60 bg-amber-50/90 px-4 py-3 text-xs text-amber-800 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-200 space-y-1">
                <p className="font-black">{t('oauth_callback.no_opener_title')}</p>
                <p className="font-semibold leading-relaxed">{t('oauth_callback.no_opener_desc')}</p>
              </div>
            )}

            <div className="mt-5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-3.5 py-3 dark:border-dream-border dark:bg-dream-surface">
              <div className="text-[11px] font-bold tracking-wide text-gray-400 dark:text-gray-400">
                {t('oauth_callback.authorization_code')}
              </div>
              <code className="mt-1.5 block break-all select-all text-[13px] text-gray-800 dark:text-gray-100">
                {code}
              </code>
              {state ? (
                <>
                  <div className="mt-2.5 text-[11px] font-bold tracking-wide text-gray-400 dark:text-gray-400">
                    {t('oauth_callback.state')}
                  </div>
                  <code className="mt-1 block break-all select-all text-xs text-gray-500 dark:text-gray-300">
                    {state}
                  </code>
                </>
              ) : null}
            </div>

            <div className="mt-4 flex gap-2">
              <button
                type="button"
                onClick={() => void handleCopyCode()}
                className={`flex-1 cursor-pointer rounded-2xl border-2 px-3.5 py-2.5 text-sm font-extrabold transition-colors ${
                  copied
                    ? 'border-pastel-green bg-pastel-green/40 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-900/30 dark:text-emerald-300'
                    : 'border-pastel-blue/50 bg-white text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-100 dark:hover:bg-dream-bg'
                }`}
              >
                {copied ? t('oauth_callback.copied') : t('oauth_callback.copy_code')}
              </button>
              <button
                type="button"
                onClick={() => window.close()}
                className="btn-puffy flex-1 cursor-pointer border-none px-3.5 py-2.5 text-sm font-extrabold text-gray-700"
              >
                {t('oauth_callback.close')}
              </button>
            </div>

            <p className={`mt-4 text-center text-[11px] font-bold ${posted || bridgeSaved ? 'text-emerald-600 dark:text-emerald-400' : 'text-gray-400'}`}>
              {posted
                ? t('oauth_callback.sent')
                : bridgeSaved
                  ? t('oauth_callback.bridge_saved')
                  : t('oauth_callback.send_failed')}
            </p>
          </>
        )}

        {status === 'error' && (
          <>
            <h1 className="m-0 text-[22px] font-black text-red-600 dark:text-red-400">
              {t('oauth_callback.error_title')}
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-gray-500 dark:text-gray-300">
              {t('oauth_callback.error_description')}
            </p>
            <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 px-3.5 py-3 text-[13px] text-red-700 dark:border-red-700/40 dark:bg-red-900/20 dark:text-red-300">
              <div>
                <b>{t('oauth_callback.error_label')}:</b> {error}
              </div>
              {errorDesc ? (
                <div className="mt-1">
                  <b>{t('oauth_callback.description_label')}:</b> {errorDesc}
                </div>
              ) : null}
            </div>
            <button
              type="button"
              onClick={() => window.close()}
              className="btn-puffy mt-4 w-full cursor-pointer border-none px-3.5 py-2.5 text-sm font-extrabold text-gray-700"
            >
              {t('oauth_callback.close')}
            </button>
          </>
        )}

        {status === 'pending' && (
          <div className="space-y-4 text-center">
            <h1 className="m-0 text-xl font-black text-gray-800 dark:text-white">
              {t('oauth_callback.pending_title')}
            </h1>
            <LoadingSpinner size="md" message={t('oauth_callback.pending_description')} className="py-4" />
          </div>
        )}
      </div>
    </main>
  )
}

function OAuthCallbackFallback() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-light p-4 dark:bg-gradient-dark sm:p-6">
      <LoadingSpinner size="lg" />
    </main>
  )
}

/**
 * EN: Suspense boundary wrapping query parameter inspection on OAuth callback route.
 * JA: OAuth コールバックルートでクエリパラメータ取得を包む Suspense 境界コンポーネント。
 */
export default function OAuthCallbackPage() {
  return (
    <Suspense fallback={<OAuthCallbackFallback />}>
      <OAuthCallbackInner />
    </Suspense>
  )
}

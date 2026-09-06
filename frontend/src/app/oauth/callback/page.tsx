'use client'
/**
 * OAuth 2.0 Authorization Code Flow の「リダイレクト先」ページ。
 *
 * ルート: `/oauth/callback`
 *
 * このページは、Google / Microsoft (OneDrive) / Dropbox など、
 * OAuth 2.0 の `redirect_uri` に指定されるランディングページである。
 *
 * フロー:
 *   1. バックアップ保存先設定画面 (親ウィンドウ) が
 *      `window.open(auth_url, '_blank', ...)` で認可ポップアップを開く。
 *   2. ユーザーが Google (OneDrive / Dropbox) 上で許可すると、
 *      認可サーバーはこのページに `?code=...&state=...` を付けてリダイレクトする。
 *   3. このページ (ポップアップ内) は:
 *        (a) `code` / `state` / `error` を URL から取り出し、
 *        (b) `window.opener.postMessage({ source:'sector-tail-oauth', ... })` で
 *            親ウィンドウに通知し、
 *        (c) ポップアップが閉じてしまった or postMessage が届かなかった場合の
 *            フォールバックとして `localStorage` にも結果を一時保存する
 *            (親側 BackupStorageTargetsEditor が `storage` イベントで拾える)。
 *        (d) 数秒後に自身をクローズする。
 *   4. 親ウィンドウ (BackupStorageTargetsEditor) が message を受信し、
 *      バックエンド `/api/backup/destinations/oauth/callback` を叩いて
 *      `access_token` / `refresh_token` を取得・保存する。
 *
 * 修正 (今回, 不具合 ①):
 *   - 親ウィンドウが何らかの理由で再描画されてしまった場合に備え、
 *     `localStorage` (タブ間共有) にも結果を一時保存する。
 *     親側はこの値を pop して認証コードを受け取り、新規作成モーダルでも
 *     確実に OAuth 結果を反映できるようにする。
 *   - `unload` のタイミングでも postMessage を再送する (best-effort)。
 *
 * このページは認証不要で単独動作する。
 */
import { Suspense, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { useI18n } from '@/contexts/I18nContext'

// 修正 (不具合 ①): ポップアップ -> 親 のフォールバック共有チャネル。
const OAUTH_RESULT_BRIDGE_KEY = 'sector-tail:oauth-result-bridge'

function OAuthCallbackInner() {
  const params = useSearchParams()
  const { t } = useI18n()
  const code = params.get('code') || ''
  const state = params.get('state') || ''
  const error = params.get('error') || ''
  const errorDesc = params.get('error_description') || ''

  const [copied, setCopied] = useState(false)
  const [posted, setPosted] = useState(false)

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

    // 1) postMessage で親ウィンドウに通知 (最優先)。
    let postedOnce = false
    const tryPost = () => {
      try {
        if (window.opener && !window.opener.closed) {
          window.opener.postMessage(payload, window.location.origin)
          postedOnce = true
          setPosted(true)
        }
      } catch {
        // Cross-origin の場合もあるため無視する
      }
    }
    tryPost()

    // 2) 修正 (不具合 ①):
    //    フォールバックとして localStorage にも書く。
    //    親側 BackupStorageTargetsEditor が `storage` イベントで拾える。
    //    存在は OAUTH_RESULT_BRIDGE_KEY、消費後は親が削除する。
    try {
      window.localStorage.setItem(
        OAUTH_RESULT_BRIDGE_KEY,
        JSON.stringify(payload),
      )
    } catch {
      /* noop */
    }

    // postMessage が落ちた場合に備え、500ms 後にも再送 (1 回のみ)
    const retryTimer = window.setTimeout(() => {
      if (!postedOnce) tryPost()
    }, 500)

    // 3) ポップアップを自動クローズする猶予タイマー。
    const closeTimer = window.setTimeout(() => {
      if (window.opener && !window.opener.closed) {
        try {
          window.close()
        } catch {
          /* noop */
        }
      }
    }, 2500)

    // unload で再送 (best-effort)
    const onUnload = () => {
      try {
        if (window.opener && !window.opener.closed) {
          window.opener.postMessage(payload, window.location.origin)
        }
      } catch {
        /* noop */
      }
    }
    window.addEventListener('beforeunload', onUnload)

    return () => {
      window.clearTimeout(retryTimer)
      window.clearTimeout(closeTimer)
      window.removeEventListener('beforeunload', onUnload)
    }
  }, [code, state, error, errorDesc])

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      /* noop */
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-gradient-light p-6 font-sans dark:bg-gradient-dark">
      <div className="card-puffy w-full max-w-[520px] px-7 py-8">
        {status === 'success' && (
          <>
            <h1 className="m-0 text-[22px] font-black text-gray-800 dark:text-white">
              {t('oauth_callback.success_title')}
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-gray-500 dark:text-gray-300">
              {t('oauth_callback.success_description')}<br />
              {t('oauth_callback.manual_description')}
            </p>

            <div className="mt-5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-3.5 py-3 dark:border-dream-border dark:bg-dream-surface">
              <div className="text-[11px] font-bold tracking-wide text-gray-400 dark:text-gray-500">
                {t('oauth_callback.authorization_code')}
              </div>
              <code className="mt-1.5 block break-all text-[13px] text-gray-800 dark:text-gray-100">
                {code}
              </code>
              {state ? (
                <>
                  <div className="mt-2.5 text-[11px] font-bold tracking-wide text-gray-400 dark:text-gray-500">
                    {t('oauth_callback.state')}
                  </div>
                  <code className="mt-1 block break-all text-xs text-gray-500 dark:text-gray-300">
                    {state}
                  </code>
                </>
              ) : null}
            </div>

            <div className="mt-4 flex gap-2">
              <button
                onClick={copyCode}
                className={`flex-1 cursor-pointer rounded-2xl border-2 px-3.5 py-2.5 text-sm font-extrabold transition-colors ${copied
                  ? 'border-pastel-green bg-pastel-green/40 text-green-700 dark:text-green-300'
                  : 'border-pastel-blue/50 bg-white text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-100 dark:hover:bg-dream-bg'}`}
              >
                {copied ? t('oauth_callback.copied') : t('oauth_callback.copy_code')}
              </button>
              <button
                onClick={() => window.close()}
                className="btn-puffy flex-1 cursor-pointer border-none px-3.5 py-2.5 text-sm font-extrabold text-gray-700"
              >
                {t('oauth_callback.close')}
              </button>
            </div>

            <p
              className={`mt-4 text-center text-[11px] font-bold ${posted ? 'text-green-500' : 'text-gray-400'}`}
            >
              {posted ? t('oauth_callback.sent') : t('oauth_callback.send_failed')}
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
              <div><b>{t('oauth_callback.error_label')}:</b> {error}</div>
              {errorDesc ? <div style={{ marginTop: 4 }}><b>{t('oauth_callback.description_label')}:</b> {errorDesc}</div> : null}
            </div>
            <button
              onClick={() => window.close()}
              className="btn-puffy mt-4 w-full cursor-pointer border-none px-3.5 py-2.5 text-sm font-extrabold text-gray-700"
            >
              {t('oauth_callback.close')}
            </button>
          </>
        )}

        {status === 'pending' && (
          <>
            <h1 className="m-0 text-xl font-black text-gray-800 dark:text-white">
              {t('oauth_callback.pending_title')}
            </h1>
            <p className="mt-3 text-sm text-gray-500 dark:text-gray-300">
              {t('oauth_callback.pending_description')}
            </p>
          </>
        )}
      </div>
    </main>
  )
}

function OAuthCallbackFallback() {
  const { t } = useI18n()
  return (
        <main className="flex min-h-screen items-center justify-center bg-gradient-light text-gray-500 dark:bg-gradient-dark dark:text-gray-300">
          {t('common.loading')}
        </main>
  )
}

export default function OAuthCallbackPage() {
  return (
    <Suspense fallback={<OAuthCallbackFallback />}>
      <OAuthCallbackInner />
    </Suspense>
  )
}

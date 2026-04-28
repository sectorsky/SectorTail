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

// 修正 (不具合 ①): ポップアップ -> 親 のフォールバック共有チャネル。
const OAUTH_RESULT_BRIDGE_KEY = 'sector-tail:oauth-result-bridge'

function OAuthCallbackInner() {
  const params = useSearchParams()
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
    <main
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'linear-gradient(135deg,#fde7f3 0%,#e6f0ff 100%)',
        padding: '24px',
        fontFamily: 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: 520,
          background: '#ffffff',
          borderRadius: 24,
          boxShadow: '0 12px 40px rgba(70,80,120,.18)',
          padding: '32px 28px',
          border: '1px solid rgba(180,200,230,.3)',
        }}
      >
        {status === 'success' && (
          <>
            <h1 style={{ margin: 0, fontSize: 22, fontWeight: 900, color: '#2c3e50' }}>
              ✅ 認可が完了しました
            </h1>
            <p style={{ marginTop: 12, color: '#5b6b80', fontSize: 14, lineHeight: 1.6 }}>
              ウィンドウは自動で閉じられ、元の画面でトークンを取得します。<br />
              閉じない場合は、下の <b>Authorization Code</b> を元の画面に貼り付けてください。
            </p>

            <div
              style={{
                marginTop: 20,
                background: '#f6f8fc',
                border: '1px solid #dde5f0',
                borderRadius: 16,
                padding: '12px 14px',
              }}
            >
              <div style={{ fontSize: 11, fontWeight: 700, color: '#7a8aa0', letterSpacing: '.04em' }}>
                AUTHORIZATION CODE
              </div>
              <code
                style={{
                  display: 'block',
                  marginTop: 6,
                  fontSize: 13,
                  color: '#2c3e50',
                  wordBreak: 'break-all',
                }}
              >
                {code}
              </code>
              {state ? (
                <>
                  <div
                    style={{
                      fontSize: 11,
                      fontWeight: 700,
                      color: '#7a8aa0',
                      letterSpacing: '.04em',
                      marginTop: 10,
                    }}
                  >
                    STATE
                  </div>
                  <code
                    style={{
                      display: 'block',
                      marginTop: 4,
                      fontSize: 12,
                      color: '#5b6b80',
                      wordBreak: 'break-all',
                    }}
                  >
                    {state}
                  </code>
                </>
              ) : null}
            </div>

            <div style={{ display: 'flex', gap: 8, marginTop: 18 }}>
              <button
                onClick={copyCode}
                style={{
                  flex: 1,
                  padding: '10px 14px',
                  borderRadius: 14,
                  border: '1px solid #bcd0ee',
                  background: copied ? '#d6f5e0' : '#ffffff',
                  color: '#2c3e50',
                  fontWeight: 800,
                  cursor: 'pointer',
                }}
              >
                {copied ? 'コピーしました' : 'Code をコピー'}
              </button>
              <button
                onClick={() => window.close()}
                style={{
                  flex: 1,
                  padding: '10px 14px',
                  borderRadius: 14,
                  border: 'none',
                  background: 'linear-gradient(90deg,#fbcfe8,#bfdbfe)',
                  color: '#2c3e50',
                  fontWeight: 800,
                  cursor: 'pointer',
                }}
              >
                ウィンドウを閉じる
              </button>
            </div>

            <p
              style={{
                marginTop: 16,
                fontSize: 11,
                color: posted ? '#22a06b' : '#9aa6b8',
                textAlign: 'center',
              }}
            >
              {posted
                ? '元の画面にコードを送信しました。'
                : '元の画面にコードを送信できませんでした。手動で貼り付けてください。'}
            </p>
          </>
        )}

        {status === 'error' && (
          <>
            <h1 style={{ margin: 0, fontSize: 22, fontWeight: 900, color: '#b23b3b' }}>
              ❌ 認可に失敗しました
            </h1>
            <p style={{ marginTop: 12, color: '#5b6b80', fontSize: 14, lineHeight: 1.6 }}>
              認可サーバーからエラーが返されました。元の画面に戻って再試行してください。
            </p>
            <div
              style={{
                marginTop: 16,
                background: '#fff1f1',
                border: '1px solid #f4c7c7',
                borderRadius: 16,
                padding: '12px 14px',
                color: '#933',
                fontSize: 13,
              }}
            >
              <div><b>error:</b> {error}</div>
              {errorDesc ? <div style={{ marginTop: 4 }}><b>description:</b> {errorDesc}</div> : null}
            </div>
            <button
              onClick={() => window.close()}
              style={{
                marginTop: 18,
                width: '100%',
                padding: '10px 14px',
                borderRadius: 14,
                border: 'none',
                background: 'linear-gradient(90deg,#fbcfe8,#bfdbfe)',
                color: '#2c3e50',
                fontWeight: 800,
                cursor: 'pointer',
              }}
            >
              ウィンドウを閉じる
            </button>
          </>
        )}

        {status === 'pending' && (
          <>
            <h1 style={{ margin: 0, fontSize: 20, fontWeight: 900, color: '#2c3e50' }}>
              認可情報を読み取り中...
            </h1>
            <p style={{ marginTop: 12, color: '#5b6b80', fontSize: 14 }}>
              URL に <code>code</code> も <code>error</code> も付いていません。
              このページは OAuth プロバイダからのリダイレクト先として使われます。
            </p>
          </>
        )}
      </div>
    </main>
  )
}

export default function OAuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <main
          style={{
            minHeight: '100vh',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#5b6b80',
          }}
        >
          Loading...
        </main>
      }
    >
      <OAuthCallbackInner />
    </Suspense>
  )
}

'use client'
/**
 * OAuth 2.0 Authorization Code Flow の「リダイレクト先」ページ。
 *
 * ルート: `/oauth/callback`
 *
 * このページは、Google / Microsoft (OneDrive) / Dropbox など、
 * OAuth 2.0 の `redirect_uri` に指定されるランディングページである。
 *
 * 従来 Next.js の `app/` 配下にこのルートが存在せず、
 * 認可サーバーから `http://localhost:3002/oauth/callback?code=...&state=...` に
 * 戻って来たときに 404 (This page could not be found) になっていた。
 * 本ファイルはその問題を解消するために新規追加されたものである。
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
 *        (c) 数秒後に自身をクローズする。
 *   4. 親ウィンドウ (BackupStorageTargetsEditor) が message を受信し、
 *      バックエンド `/api/backup/destinations/oauth/callback` を叩いて
 *      `access_token` / `refresh_token` を取得・保存する。
 *
 * ポップアップブロッカー等で `window.opener` が使えない場合のフォールバック:
 *   - code / state を画面に表示し、ユーザーが手動でコピーできるようにする。
 *   - 親ウィンドウ側は、message を受信できなくても `window.prompt` を用いた
 *     旧フローで code を受け取れるよう後方互換を維持してある。
 *
 * このページは認証不要で単独動作する。
 * (AuthProvider 下にあるが、ログインの有無に関わらず描画される単なる表示ページ。)
 */
import { Suspense, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'next/navigation'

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
    // 親ウィンドウに結果を通知する。
    // targetOrigin は同一オリジンのみ (window.location.origin) に絞る。
    if (typeof window === 'undefined') return
    const payload = {
      source: 'sector-tail-oauth',
      type: error ? 'error' : 'success',
      code,
      state,
      error,
      error_description: errorDesc,
    }
    try {
      if (window.opener && !window.opener.closed) {
        window.opener.postMessage(payload, window.location.origin)
        setPosted(true)
      }
    } catch {
      // Cross-origin の場合もあるため無視する
    }

    // postMessage が通れば、数秒後にウィンドウを自動で閉じる。
    // (ユーザーが閉じたくない場合はすぐ操作するので、猶予を持たせる)
    const timer = window.setTimeout(() => {
      if (window.opener && !window.opener.closed) {
        try {
          window.close()
        } catch {
          /* noop */
        }
      }
    }, 2500)
    return () => window.clearTimeout(timer)
  }, [code, state, error, errorDesc])

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      // Clipboard API が使えない場合でも UI は壊れないようにする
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
  // useSearchParams を使うため Suspense で包む (Next.js 16 の要件)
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

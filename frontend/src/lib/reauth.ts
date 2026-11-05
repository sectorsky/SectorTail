/**
 * EN: Step-up reauthentication helper and token cache for high-risk administrative operations.
 * JA: 高危険度な管理者操作向けのステップアップ再認証ヘルパーおよびトークン管理モジュール。
 */

import axios from 'axios'
import { getApiBase } from '@/lib/api'

let pendingToken: string | null = null

/**
 * EN: Store reauthentication token issued following step-up challenge.
 * JA: ステップアップ再認証完了後に発行された再認証トークンを保持する。
 */
export function setReauthToken(token: string) {
  pendingToken = token
}

/**
 * EN: Consume and return held reauthentication token, resetting cache.
 * JA: 保持中の再認証トークンを取り出して消費しキャッシュを初期化する。
 */
export function getReauthToken(): string | null {
  const t = pendingToken
  pendingToken = null
  return t
}

/**
 * EN: Check whether an API error indicates a step-up reauthentication challenge.
 * JA: APIエラーが再認証要求（403 step-up）であるかを判定する。
 */
export function isReauthRequired(err: any): boolean {
  const status = err?.response?.status
  const detail = err?.response?.data?.detail
  return (
    status === 403
    && typeof detail === 'string'
    && detail.startsWith('i18n:auth.reauth_required')
  )
}

/**
 * EN: Wrap API invocation prompting for step-up reauthentication upon 403 challenge.
 * JA: 再認証要求（403）受領時に再認証モーダルを表示し再試行を行うAPIラッパー。
 */
export async function withReauth<T>(fn: () => Promise<T>): Promise<T> {
  try {
    return await fn()
  } catch (err: any) {
    if (!isReauthRequired(err)) throw err
    const completed = await new Promise<boolean>((resolve) => {
      const onCompleted = () => { cleanup(); resolve(true) }
      const onCancelled = () => { cleanup(); resolve(false) }
      const cleanup = () => {
        window.removeEventListener('sectortail:reauth-completed', onCompleted)
        window.removeEventListener('sectortail:reauth-cancelled', onCancelled)
      }
      window.addEventListener('sectortail:reauth-completed', onCompleted)
      window.addEventListener('sectortail:reauth-cancelled', onCancelled)
      window.dispatchEvent(new CustomEvent('sectortail:reauth-required'))
    })
    if (!completed) throw err
    // 再試行。X-Reauth-Token は api.ts のインターセプタが getReauthToken() 経由で付与する。
    return await fn()
  }
}

/**
 * EN: Directly execute reauthentication API call returning temporary reauth token.
 * JA: パスワードまたはMFAコードを用いて再認証APIを直接実行し再認証トークンを取得する。
 */
export async function requestReauth(
  password: string,
  totpCode: string | undefined,
  bearerToken: string,
): Promise<{ reauth_token: string; expires_in: number }> {
  const res = await axios.post(
    `${getApiBase()}/api/security/reauth`,
    { password, totp_code: totpCode || undefined },
    { headers: { Authorization: `Bearer ${bearerToken}` } },
  )
  return res.data
}

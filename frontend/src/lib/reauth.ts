// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Step-up reauthentication helper and token cache for high-risk administrative operations.
 * JA: 高危険度な管理者操作向けのステップアップ再認証ヘルパーおよびトークン管理モジュール。
 */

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
 * EN: Error thrown when the user cancels the step-up reauthentication modal without submitting credentials.
 * JA: ユーザーが認証情報を送信せずに再認証モーダルをキャンセルした際に送出されるエラー。
 */
export class ReauthCancelledError extends Error {
  constructor() {
    super('Step-up re-authentication was cancelled by the user.')
    this.name = 'ReauthCancelledError'
  }
}

/**
 * EN: Determine whether an error represents intentional user cancellation of step-up reauthentication.
 * JA: エラーがユーザーによる意図的な再認証キャンセルであるかを判定する。
 */
export function isReauthCancelled(err: unknown): boolean {
  return (
    err instanceof ReauthCancelledError ||
    (typeof err === 'object' &&
      err !== null &&
      (err as { name?: string }).name === 'ReauthCancelledError')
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
    const completed = await new Promise<boolean>((resolve, reject) => {
      const onCompleted = () => { cleanup(); resolve(true) }
      const onCancelled = () => { cleanup(); resolve(false) }
      const cleanup = () => {
        window.removeEventListener('sectortail:reauth-completed', onCompleted)
        window.removeEventListener('sectortail:reauth-cancelled', onCancelled)
      }
      window.addEventListener('sectortail:reauth-completed', onCompleted)
      window.addEventListener('sectortail:reauth-cancelled', onCancelled)
      const reqEvent = new CustomEvent('sectortail:reauth-required', {
        detail: { handled: false },
      })
      window.dispatchEvent(reqEvent)
      // EN: Reject immediately with original 403 if no ReauthModal listener is mounted to prevent permanent hang.
      // JA: ReauthModal 未マウント時に Promise が永久待機しないよう、捕捉されなければ元の 403 で即座に拒否する。
      if (!reqEvent.detail?.handled) {
        cleanup()
        reject(err)
      }
    })
    if (!completed) throw new ReauthCancelledError()
    // EN: Retry original call; X-Reauth-Token is attached via api.ts interceptor from getReauthToken().
    // JA: 再試行。X-Reauth-Token は api.ts のインターセプタが getReauthToken() 経由で付与する。
    return await fn()
  }
}

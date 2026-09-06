/**
 * [今回追加] 高危険操作の再認証 (step-up auth) ヘルパー。
 *
 * 仕組み:
 *   1. 高危険操作 API (サーバー削除 / 強制停止 / ユーザー削除) が再認証トークン未提示の
 *      リクエストに対して 403 + "i18n:auth.reauth_required" を返す。
 *   2. withReauth() がこのエラーを検出すると、再認証モーダル表示イベント
 *      (sectortail:reauth-required) を発行する。モーダル本体は
 *      components/ReauthModal.tsx で、AppLayout (全認証ページ共通) にマウント済み。
 *   3. ユーザーがパスワード (+ MFA 有効時は TOTP) を入力すると
 *      /api/security/reauth が短期の再認証トークン (scope=reauth) を発行し、
 *      完了イベント (sectortail:reauth-completed) で元のリクエストを 1 回だけ再試行する。
 *      再試行時は lib/api.ts のリクエストインターセプタが X-Reauth-Token ヘッダを
 *      自動付与する。
 *
 * トークンはモジュール内変数 (メモリ) のみに保持し、localStorage / Cookie には
 * 保存しない (画面リロードで失効する短期トークンのため永続化しない)。
 */
import axios from 'axios'
import { getApiBase } from '@/lib/api'

let pendingToken: string | null = null

/** 再認証完了後に発行された再認証トークンを保持する (1 回の再試行で消費)。 */
export function setReauthToken(token: string) {
  pendingToken = token
}

/** 保持中の再認証トークンを取り出して消費する (未設定なら null)。 */
export function getReauthToken(): string | null {
  const t = pendingToken
  pendingToken = null
  return t
}

/** API エラーが「再認証要求」かどうかを判定する。 */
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
 * 再認証が必要な API 呼び出しをラップする。
 *
 * 再認証要求 (403) を受けた場合のみ、モーダル → トークン取得 → 1 回だけ再試行する。
 * モーダルでキャンセルされた場合は元のエラーをそのまま再送出する
 * (呼び出し側の既存エラーハンドリングで扱える)。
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
 * 再認証 API の直接呼び出し (ReauthModal から使用)。
 * 認証トークン (Bearer) は api インスタンス経由ではなく明示的に付ける。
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

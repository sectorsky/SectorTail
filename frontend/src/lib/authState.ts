/**
 * 保存先の認証状態 (BackupDestinationAuthState) を
 * フロントで一貫して導出するためのユーティリティ。
 *
 * 修正 (不具合 ①):
 *   - 編集画面で保存後に毎回「認証済み(期限切れ)」になっていた問題を修正。
 *     原因は `deriveAuthState` が単純に `expires_at < now` だけで `expired`
 *     と判定していたこと。実行系では refresh_token を用いて自動再取得できるため、
 *     UI 上も `refresh_token` 保存済み (= server-side で更新可能) なら
 *     `authenticated` を返すようにする。
 *   - バックエンドが `has_refresh_token` / `has_access_token` / `has_client_secret`
 *     metadata を返すようになったため、`target` 経由でそれらも参照する。
 */
import { BackupDestinationAuthState, BackupStorageType, BackupStorageTarget } from '@/types'

/** OAuth ベースの保存先種別 */
const OAUTH_TYPES: BackupStorageType[] = ['google_drive', 'onedrive', 'dropbox']
export function isOAuthType(type: BackupStorageType): boolean {
  return OAUTH_TYPES.includes(type)
}

/** 保存先種別ごとの必須 credential 項目 (未入力なら not_configured 扱い) */
export const REQUIRED_CREDS: Record<BackupStorageType, string[]> = {
  local: [],
  google_drive: ['client_id', 'client_secret'],
  onedrive: ['client_id'],
  dropbox: ['client_id'],
  s3: ['access_key_id', 'secret_access_key', 'bucket'],
  ftp: ['host', 'username'],
  ftps: ['host', 'username'],
  sftp: ['host', 'username'],
  smb: ['server', 'share'],
  cifs: ['server', 'share'],
}

/**
 * 修正: バックエンドから返される「登録済みを示すマスク値」 `••••••••` は
 *       値が存在するものとして扱う。
 */
export const SECRET_MASK = '••••••••'
export function isSecretPresent(value: any): boolean {
  if (value === null || value === undefined) return false
  if (typeof value !== 'string') return !!value
  if (value.length === 0) return false
  return true
}

function nowSec(): number {
  return Math.floor(Date.now() / 1000)
}

/**
 * credentials から認証状態を推論する。
 *
 * 修正 (不具合 ①):
 *   `target` 引数を受け取り、`has_refresh_token` などの metadata を考慮する。
 *   refresh_token が保存済みなら、access_token が期限切れでも `authenticated` 扱い。
 *   (実行系では `_ensure_oauth_token` が自動 refresh するため。)
 */
export function deriveAuthState(
  type: BackupStorageType,
  credentials: Record<string, any>,
  current: BackupDestinationAuthState | undefined,
  remotePath?: string,
  target?: BackupStorageTarget,
): BackupDestinationAuthState {
  if (type === 'local') {
    if (!remotePath && !credentials?.path) return 'not_configured'
    if (current === 'error') return 'error'
    return current || 'authenticated'
  }

  const required = REQUIRED_CREDS[type] || []
  const missing = required.filter((key) => !isSecretPresent(credentials?.[key]))
  if (missing.length > 0) return 'not_configured'

  // OAuth 系: access_token / refresh_token / expires_at を多角的に判定
  if (isOAuthType(type)) {
    const hasToken = isSecretPresent(credentials?.access_token) || !!target?.has_access_token
    const hasRefresh = isSecretPresent(credentials?.refresh_token) || !!target?.has_refresh_token
    if (!hasToken) {
      // access_token なしでも client が揃っていれば `configured` (これから OAuth)
      return 'configured'
    }

    // refresh_token が保存済みなら、サーバー側で自動 refresh できるので
    // 期限切れでも UI 上は `authenticated` を維持する。これが今回の核心修正。
    if (hasRefresh) {
      if (current === 'error') return 'error'
      return 'authenticated'
    }

    // refresh_token なし → expires_at で判定
    const expiresAt = Number(credentials?.expires_at || target?.expires_at || 0)
    if (expiresAt && expiresAt > 0 && expiresAt < nowSec() - 5) return 'expired'
    if (current === 'error') return 'error'
    return current === 'expired' ? 'expired' : 'authenticated'
  }

  // S3 / FTP 系 / SMB
  if (current === 'authenticated') return 'authenticated'
  if (current === 'error') return 'error'
  if (current === 'expired') return 'expired'
  return 'configured'
}

/** 保存先ターゲットオブジェクトから credentials を安全に取得する */
export function readCredentials(target: BackupStorageTarget | null | undefined): Record<string, any> {
  if (!target) return {}
  if (target.credentials && typeof target.credentials === 'object') return target.credentials
  if (!target.credentials_json) return {}
  try {
    return JSON.parse(target.credentials_json)
  } catch {
    return {}
  }
}

/**
 * フォルダ選択ボタンを押してよいか。
 * 修正 (不具合 ①): バックエンドの metadata `has_access_token` も考慮する
 *   (UI 上の credentials が masked のみでも、保存済みなら true と扱う)。
 */
export function canBrowseDestination(
  type: BackupStorageType,
  credentials: Record<string, any>,
  target?: BackupStorageTarget,
): boolean {
  if (isOAuthType(type)) {
    const ok = isSecretPresent(credentials?.access_token) || !!target?.has_access_token
    if (!ok) return false
  }
  if (type === 's3' && !(isSecretPresent(credentials?.access_key_id) && credentials?.bucket)) return false
  if ((type === 'ftp' || type === 'ftps' || type === 'sftp') && !credentials?.host) return false
  if ((type === 'smb' || type === 'cifs') && !(credentials?.server && credentials?.share)) return false
  return true
}

export function nextActionHintKey(type: BackupStorageType, state: BackupDestinationAuthState): string {
  if (state === 'authenticated') return 'backup.destination.hint.authenticated'
  if (state === 'expired') {
    if (isOAuthType(type)) return 'backup.destination.hint.expiredOauth'
    return 'backup.destination.hint.expiredGeneric'
  }
  if (state === 'error') return 'backup.destination.hint.error'
  if (state === 'not_configured') {
    switch (type) {
      case 'google_drive':
      case 'onedrive':
      case 'dropbox':
        return 'backup.destination.hint.notConfiguredOauth'
      case 's3':
        return 'backup.destination.hint.notConfiguredS3'
      case 'ftp':
      case 'ftps':
      case 'sftp':
        return 'backup.destination.hint.notConfiguredFtp'
      case 'smb':
      case 'cifs':
        return 'backup.destination.hint.notConfiguredSmb'
      default:
        return 'backup.destination.hint.notConfiguredGeneric'
    }
  }
  if (isOAuthType(type)) return 'backup.destination.hint.configuredOauth'
  return 'backup.destination.hint.configuredGeneric'
}

/**
 * (互換) 直接文字列を返す API。
 * [第6回改修: 指示10] i18n 対応。翻訳関数 t を渡すと ja/en の文言を返す。
 * t を渡さない既存呼び出しは従来の日本語既定値にフォールバックする (後方互換)。
 * 新規コードは nextActionHintKey() + t() の組み合わせを使うこと。
 */
export function nextActionHint(
  type: BackupStorageType,
  state: BackupDestinationAuthState,
  t?: (key: string) => string,
): string {
  // [第6回追加] 翻訳関数があれば i18n キー経由で解決する
  // (キーが辞書に無い場合 t はキー文字列をそのまま返すため、それを検出して
  //  日本語既定値へフォールバックする = 安全なフォールバック)。
  if (t) {
    const localized = t(nextActionHintKey(type, state))
    if (localized && !localized.startsWith('backup.destination.hint.')) return localized
  }
  if (state === 'authenticated') return 'フォルダ選択が可能です'
  if (state === 'expired') {
    if (isOAuthType(type)) return 'OAuth トークンが期限切れです。トークン更新または再ログインしてください。'
    return '認証が期限切れです。再接続してください。'
  }
  if (state === 'error') return '直前の接続/認証に失敗しました。設定を見直してください。'
  if (state === 'not_configured') {
    switch (type) {
      case 'google_drive':
      case 'onedrive':
      case 'dropbox':
        return 'Client ID / Client Secret を入力してから OAuth ログインしてください。'
      case 's3':
        return 'Access Key / Secret / Bucket を入力してから接続確認してください。'
      case 'ftp':
      case 'ftps':
      case 'sftp':
        return 'ホスト・ユーザー名などを入力してから接続確認してください。'
      case 'smb':
      case 'cifs':
        return 'サーバー・共有名などを入力してから接続確認してください。'
      default:
        return '必要な設定項目を入力してください。'
    }
  }
  if (isOAuthType(type)) return 'OAuth ログインを実行してください。'
  return '接続確認を実行してください。'
}

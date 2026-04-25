/**
 * 保存先の認証状態 (BackupDestinationAuthState) を
 * フロントで一貫して導出するためのユーティリティ。
 *
 * 新規追加: Google Drive / S3 / OneDrive / Dropbox / FTP / FTPS / SFTP / SMB・CIFS の
 * 認証状態を、編集中の credentials と過去の接続テスト結果 (last_test_status /
 * auth_state) から決定論的に再計算する。
 *
 * - 「設定が欠けている」  → `not_configured`
 * - 「必要項目は入ったが OAuth ログイン/接続テスト前」 → `configured`
 * - 「OAuth 済み or 接続テスト成功」  → `authenticated`
 * - 「OAuth 期限切れ」 → `expired`
 * - 「直近の接続テストが失敗 / API エラー」 → `error`
 *
 * 修正 (今回):
 *   - `nextActionHint` は直接テキストを返さず、**翻訳キー** を返すように変更。
 *     呼び出し側で `t(key)` を適用することで、en/ja 両方に対応できるようにする。
 *     併せて既定英語/日本語のラベルを返す `nextActionHintKey` も公開する。
 *   - マスク (`••••••••`) で DB から引き戻された Client Secret / Access Token を
 *     「値あり」として扱うかどうかの判定を `isSecretPresent` にまとめる。
 */
import { BackupDestinationAuthState, BackupStorageType, BackupStorageTarget } from '@/types'

/** OAuth ベースの保存先種別 */
const OAUTH_TYPES: BackupStorageType[] = ['google_drive', 'onedrive', 'dropbox']
export function isOAuthType(type: BackupStorageType): boolean {
  return OAUTH_TYPES.includes(type)
}

/** 保存先種別ごとの必須 credential 項目 (未入力なら not_configured 扱い) */
export const REQUIRED_CREDS: Record<BackupStorageType, string[]> = {
  local: [], // remote_path (= 保存先パス) で判定する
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
 *       値が存在するものとして扱う。`isSecretPresent` を使って両方を許容。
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
 * `current` は「ユーザーが明示的にテストをパスした結果」を優先する。
 * ただし、以下のようにフィールドが変更されて整合が取れない場合は
 * current を無視してフィールドベースの状態に落とす:
 *   - OAuth 型で access_token が消えた
 *   - OAuth 型で expires_at が切れた
 *   - 必須 credential が抜けた
 */
export function deriveAuthState(
  type: BackupStorageType,
  credentials: Record<string, any>,
  current: BackupDestinationAuthState | undefined,
  remotePath?: string,
): BackupDestinationAuthState {
  // ローカルはパス入力さえあれば authenticated と扱う (エラーは connection test で上書き)
  if (type === 'local') {
    if (!remotePath && !credentials?.path) return 'not_configured'
    if (current === 'error') return 'error'
    return current || 'authenticated'
  }

  const required = REQUIRED_CREDS[type] || []
  const missing = required.filter((key) => !isSecretPresent(credentials?.[key]))
  if (missing.length > 0) return 'not_configured'

  // OAuth 系: access_token の有無と有効期限で判定
  if (isOAuthType(type)) {
    const hasToken = isSecretPresent(credentials?.access_token)
    if (!hasToken) return 'configured'
    const expiresAt = Number(credentials.expires_at || 0)
    if (expiresAt && expiresAt > 0 && expiresAt < nowSec() - 5) return 'expired'
    // 直近のテストで失敗している場合はエラーを優先
    if (current === 'error') return 'error'
    return current === 'expired' ? 'expired' : 'authenticated'
  }

  // S3 / FTP 系 / SMB: credential は揃っているので configured or current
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

/** フォルダ選択ボタンを押してよいか (OAuth 必須型はトークンが無ければ不可) */
export function canBrowseDestination(type: BackupStorageType, credentials: Record<string, any>): boolean {
  if (isOAuthType(type) && !isSecretPresent(credentials?.access_token)) return false
  if (type === 's3' && !(isSecretPresent(credentials?.access_key_id) && credentials?.bucket)) return false
  if ((type === 'ftp' || type === 'ftps' || type === 'sftp') && !credentials?.host) return false
  if ((type === 'smb' || type === 'cifs') && !(credentials?.server && credentials?.share)) return false
  return true
}

/**
 * 修正: 保存先種別ごとの、次に取るべきアクションヒントを **翻訳キー** で返す。
 *       UI 側で `t(nextActionHintKey(...))` として使うことで、en/ja 両対応になる。
 */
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
  // configured
  if (isOAuthType(type)) return 'backup.destination.hint.configuredOauth'
  return 'backup.destination.hint.configuredGeneric'
}

/**
 * 互換のため、旧来の直接文字列返却 API も残す。
 * (i18n コンテキストを持たない所から呼ぶ場合のフォールバック。)
 */
export function nextActionHint(type: BackupStorageType, state: BackupDestinationAuthState): string {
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
  // configured
  if (isOAuthType(type)) return 'OAuth ログインを実行してください。'
  return '接続確認を実行してください。'
}

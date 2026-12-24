// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Storage destination authentication state resolution and credential requirements.
 * JA: 保存先ストレージの認証状態解決および必須クレデンシャル定義。
 */

import { BackupDestinationAuthState, BackupStorageType, BackupStorageTarget } from '@/types'

/**
 * EN: OAuth-based storage destination types.
 * JA: OAuth認証を使用する保存先種別識別子。
 */
const OAUTH_TYPES: BackupStorageType[] = ['google_drive', 'onedrive', 'dropbox']
export function isOAuthType(type: BackupStorageType): boolean {
  return OAUTH_TYPES.includes(type)
}

/**
 * EN: Required credential keys per storage destination type.
 * JA: 保存先種別ごとの必須クレデンシャル設定項目。
 */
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
  webdav: ['url', 'username', 'password'],
}

/**
 * EN: Check whether a credential value is non-empty, treating masked placeholders as configured.
 * JA: マスク済みプレースホルダーを登録済みとみなし、値が設定されているかを判定する。
 */
export const SECRET_MASK = '••••••••'
export function isSecretPresent(value: any): boolean {
  if (value === null || value === undefined) return false
  if (typeof value !== 'string') return !!value
  if (value.length === 0) return false
  return true
}

/** EN: Drops masked values, which only mean that the server keeps the real one. JA: サーバーが保持していることを示すだけの、伏せ字の値を取り除く。 */
export function stripMaskedSecrets(credentials: Record<string, any>): Record<string, any> {
  return Object.fromEntries(Object.entries(credentials || {}).filter(([, value]) => value !== SECRET_MASK))
}

function nowSec(): number {
  return Math.floor(Date.now() / 1000)
}

export interface OAuthVaultClientInfo {
  provider: string
  client_id: string
  has_client_secret: boolean
  updated_at?: string | null
}

/**
 * EN: Infer authentication state from storage credentials, target metadata, and global OAuth vault state.
 * JA: クレデンシャル、ターゲットメタデータ、および全体 OAuth 金庫の状態から保存先の認証状態を導出する。
 */
export function deriveAuthState(
  type: BackupStorageType,
  credentials: Record<string, any>,
  current: BackupDestinationAuthState | undefined,
  remotePath?: string,
  target?: BackupStorageTarget,
  vaultClients?: OAuthVaultClientInfo[],
): BackupDestinationAuthState {
  if (type === 'local') {
    if (!remotePath && !credentials?.path) return 'not_configured'
    if (current === 'error') return 'error'
    return current || 'authenticated'
  }

  // EN: Check OAuth credentials combining per-target overrides and global OAuth vault metadata.
  // JA: OAuth 系保存先は個別入力と全体 OAuth 金庫設定を組み合わせて設定完了・トークン有効性を判定する。
  if (isOAuthType(type)) {
    const vaultMatch = vaultClients?.find((c) => c.provider === type && c.client_id && c.has_client_secret)
    const hasClientId = isSecretPresent(credentials?.client_id) || Boolean(vaultMatch?.client_id)
    const hasClientSecret =
      isSecretPresent(credentials?.client_secret) ||
      Boolean(target?.has_client_secret) ||
      Boolean(target?.vault_configured) ||
      Boolean(vaultMatch?.has_client_secret)

    if (!hasClientId || (type === 'google_drive' && !hasClientSecret)) {
      return 'not_configured'
    }

    const hasToken =
      isSecretPresent(credentials?.oauth_token_ref) ||
      isSecretPresent(credentials?.access_token) ||
      !!target?.has_access_token
    const hasRefresh = isSecretPresent(credentials?.refresh_token) || !!target?.has_refresh_token
    if (!hasToken) {
      return 'configured'
    }

    if (hasRefresh) {
      if (current === 'error') return 'error'
      return 'authenticated'
    }

    const expiresAt = Number(credentials?.expires_at || target?.expires_at || 0)
    if (expiresAt && expiresAt > 0 && expiresAt < nowSec() - 5) return 'expired'
    if (current === 'error') return 'error'
    return current === 'expired' ? 'expired' : 'authenticated'
  }

  const required = REQUIRED_CREDS[type] || []
  const missing = required.filter((key) => !isSecretPresent(credentials?.[key]))
  if (missing.length > 0) return 'not_configured'

  // S3 / FTP 系 / SMB
  if (current === 'authenticated') return 'authenticated'
  if (current === 'error') return 'error'
  if (current === 'expired') return 'expired'
  return 'configured'
}

/**
 * EN: Safely extract credentials dictionary from storage target object.
 * JA: 保存先ターゲットオブジェクトからクレデンシャル辞書を安全に抽出する。
 */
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
 * EN: Determine whether destination folder browsing can be enabled.
 * JA: 保存先フォルダ選択ブラウザの実行可否を判定する。
 */
export function canBrowseDestination(
  type: BackupStorageType,
  credentials: Record<string, any>,
  target?: BackupStorageTarget,
): boolean {
  if (isOAuthType(type)) {
    const ok =
      isSecretPresent(credentials?.oauth_token_ref) ||
      isSecretPresent(credentials?.access_token) ||
      !!target?.has_access_token
    if (!ok) return false
  }
  if (type === 's3' && !(isSecretPresent(credentials?.access_key_id) && credentials?.bucket)) return false
  if ((type === 'ftp' || type === 'ftps' || type === 'sftp') && !credentials?.host) return false
  if ((type === 'smb' || type === 'cifs') && !(credentials?.server && credentials?.share)) return false
  if (type === 'webdav' && !(credentials?.url && credentials?.username)) return false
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
 * EN: Return localized description string for backup destination authentication state.
 * JA: バックアップ保存先の認証状態に対応するローカライズ済み説明文字列を返す。
 */
export function nextActionHint(
  type: BackupStorageType,
  state: BackupDestinationAuthState,
  t?: (key: string, params?: Record<string, string | number>) => string,
): string {
  const key = nextActionHintKey(type, state)
  return t ? t(key) : key
}

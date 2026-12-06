'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Form component suite for configuring specific remote backup storage types and credentials.
 * JA: 特定の保存先プロトコルおよび認証情報を入力・設定するためのフォームコンポーネント群。
 */
import { useState } from 'react'
import {
  ChevronDown,
  ChevronRight,
  Lock,
  Server,
  Shield,
  SlidersHorizontal,
} from 'lucide-react'
import AuthStateBadge from '@/components/backup/destination/AuthStateBadge'
import S3AdvancedFields from '@/components/backup/destination/S3AdvancedFields'
import WebDavForm from '@/components/backup/destination/WebDavForm'
import { BackupDestinationAuthState, BackupStorageType } from '@/types'
import { useI18n } from '@/contexts/I18nContext'
import { SECRET_MASK, type OAuthVaultClientInfo } from '@/lib/authState'
import { translateKeySafe } from '@/lib/utils'

export const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export interface FormProps {
  credentials: Record<string, any>
  onCredentialsChange: (patch: Record<string, any>) => void
  remotePath: string
  onRemotePathChange?: (path: string) => void
  onRootBrowseRequest?: () => void
  /**
   * EN: Human-readable directory path for ID-based storage.
   * JA: ID ベース保存先用の人間可読ディレクトリパス。
   */
  rootDisplayPath?: string

  authState?: BackupDestinationAuthState
  authHint?: string
  vaultClient?: OAuthVaultClientInfo | null

  onStartOAuth?: () => void
  onRefreshOAuth?: () => void
  onTestConnection?: () => void
  busy?: boolean
}

function Label({ children, hint }: { children: React.ReactNode; hint?: string }) {
  return (
    <div className="mb-1 flex items-center justify-between">
      <span className="text-xs font-bold text-gray-500">{children}</span>
      {hint ? <span className="text-[10px] text-gray-400">{hint}</span> : null}
    </div>
  )
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <label className="block">
      <Label hint={hint}>{label}</Label>
      {children}
    </label>
  )
}

export function DestinationAuthFooter({
  state,
  hint,
}: {
  state: BackupDestinationAuthState | undefined
  hint?: string
}) {
  const s = state || 'not_configured'
  return (
    <div className="rounded-2xl border border-dashed border-pastel-blue/40 bg-white/60 px-3 py-3 dark:border-dream-border dark:bg-dream-bg/40">
      <AuthStateBadge state={s} variant="inline" hint={hint} />
    </div>
  )
}

function maskPlaceholder(credentials: Record<string, any>, key: string, savedLabel: string): string | undefined {
  if (credentials[key]) return undefined
  return savedLabel
}

/**
 * EN: Root path input field. For ID-based targets (e.g. Google Drive), prioritizes displaying
 *   `rootDisplayPath` (with folder ID hint) as readonly so changes go through the folder browser modal.
 *   For path-based targets (S3, FTP, SMB, Local), provides an editable text field for `remotePath`.
 * JA: 保存先ルートパス入力欄。Google Drive 等の ID ベース保存先では `rootDisplayPath` を優先表示
 *   (フォルダ ID は補助表示) の読み取り専用とし、フォルダ選択モーダル経由で変更させる。
 *   S3 / FTP / SMB / Local 等のパスベース保存先では `remotePath` を直接編集できるテキスト入力欄を表示する。
 */
export function RootPathField({
  storageType,
  remotePath,
  rootDisplayPath,
  onRemotePathChange,
  placeholder,
  browseDisabled,
  browseDisabledReason,
}: FormProps & {
  storageType: BackupStorageType
  placeholder?: string
  browseDisabled?: boolean
  browseDisabledReason?: string
}) {
  const { t } = useI18n()
  const isIdBased = storageType === 'google_drive' || storageType === 'onedrive'

  const helperLabelByType = (type: BackupStorageType): string => {
    switch (type) {
      case 'google_drive': return t('backup.destination.rootHelperGoogleDrive')
      case 'onedrive': return t('backup.destination.rootHelperOneDrive')
      case 'dropbox': return t('backup.destination.rootHelperDropbox')
      case 's3': return t('backup.destination.rootHelperS3')
      case 'webdav': return t('backup.destination.rootHelperWebdav')
      case 'ftp':
      case 'ftps':
      case 'sftp': return t('backup.destination.rootHelperFtp')
      case 'smb':
      case 'cifs': return t('backup.destination.rootHelperSmb')
      case 'local': return t('backup.destination.rootHelperLocal')
      default: return ''
    }
  }

  return (
    <Field
      label={t('backup.destination.rootLabel')}
      hint={helperLabelByType(storageType)}
    >
      <div className="flex items-stretch gap-2">
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={`${INPUT} flex-1 font-mono`}
          placeholder={
            isIdBased
              ? t('backup.destination.rootIdBasedPlaceholder')
              : placeholder || '/backups'
          }
        />
      </div>
      {isIdBased && rootDisplayPath && (
        <p className="mt-1 text-[11px] font-semibold text-gray-500 dark:text-gray-300">
          {t('backup.destination.rootSelectedDisplay', { path: rootDisplayPath })}
        </p>
      )}
      {browseDisabled && browseDisabledReason && (
        <p className="mt-1 text-[11px] font-semibold text-amber-600">
          {browseDisabledReason}
        </p>
      )}
    </Field>
  )
}

// ---------------------------------------------------------------------------
// Local Disk
// ---------------------------------------------------------------------------
export function LocalForm(props: FormProps) {
  const { credentials, onCredentialsChange, remotePath, onRemotePathChange, authState, authHint } = props
  const { t } = useI18n()
  return (
    <div className="space-y-3">
      <Field label={t('backup.destination.localPathLabel')} hint={t('backup.destination.localPathHint')}>
        <input
          value={remotePath}
          onChange={(ev) => onRemotePathChange?.(ev.target.value)}
          className={INPUT}
          placeholder={t('backup.destination.localPathPlaceholder')}
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
        <input
          type="checkbox"
          checked={credentials.auto_create !== false}
          onChange={(ev) => onCredentialsChange({ auto_create: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        {t('backup.destination.localAutoCreate')}
      </label>
      <p className="rounded-2xl bg-pastel-yellow/40 px-4 py-3 text-xs font-semibold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
        <Shield size={12} className="mr-1 inline" />
        {t('backup.destination.localTraversalWarning')}
      </p>
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// S3 (S3 compatible)
// ---------------------------------------------------------------------------
export function S3Form(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !(credentials.access_key_id && credentials.secret_access_key && credentials.bucket)
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label={t('s3.form.accessKeyId')}>
        <input
          value={credentials.access_key_id || ''}
          onChange={(ev) => onCredentialsChange({ access_key_id: ev.target.value })}
          className={INPUT}
          placeholder={t('s3.form.accessKeyIdPlaceholder')}
        />
      </Field>
      <Field label={t('s3.form.secretAccessKey')}>
        <input
          type="password"
          value={credentials.secret_access_key || ''}
          onChange={(ev) => onCredentialsChange({ secret_access_key: ev.target.value })}
          className={INPUT}
          placeholder={
            maskPlaceholder(credentials, 'secret_access_key', t('googleDrive.help.savedSecretPlaceholder'))
            ?? SECRET_MASK
          }
        />
      </Field>
      <Field label={t('s3.form.region')}>
        <input
          value={credentials.region || ''}
          onChange={(ev) => onCredentialsChange({ region: ev.target.value })}
          className={INPUT}
          placeholder={t('s3.form.regionPlaceholder')}
        />
      </Field>
      <Field label={t('s3.form.endpoint')}>
        <input
          value={credentials.endpoint_url || ''}
          onChange={(ev) => onCredentialsChange({ endpoint_url: ev.target.value })}
          className={INPUT}
          placeholder={t('s3.form.endpointPlaceholder')}
        />
      </Field>
      <Field label={t('s3.form.bucket')}>
        <input
          value={credentials.bucket || ''}
          onChange={(ev) => onCredentialsChange({ bucket: ev.target.value })}
          className={INPUT}
          placeholder={t('s3.form.bucketPlaceholder')}
        />
      </Field>
      <S3AdvancedFields
        credentials={credentials}
        onCredentialsChange={onCredentialsChange}
      />
      <div className="md:col-span-2">
        <RootPathField
          {...props}
          storageType="s3"
          placeholder={t('s3.form.rootPlaceholder')}
          browseDisabled={browseDisabled}
          browseDisabledReason={browseDisabled ? t('s3.help.credentialsRequired') : undefined}
        />
      </div>
      <div className="md:col-span-2">
        <DestinationAuthFooter state={authState} hint={authHint} />
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// OAuth 系共通
// ---------------------------------------------------------------------------
function OAuthCommonFields({ credentials, onCredentialsChange, vaultClient }: FormProps) {
  const { t } = useI18n()
  const savedHint = t('googleDrive.help.savedSecretPlaceholder')
  const hasVault = Boolean(vaultClient?.client_id && vaultClient?.has_client_secret)
  const hasCustomOverride = Boolean(
    (credentials.client_id && credentials.client_id !== vaultClient?.client_id) ||
      credentials.client_secret,
  )
  const [showCustomOAuth, setShowCustomOAuth] = useState<boolean>(() => !hasVault || hasCustomOverride)

  return (
    <div className="space-y-3">
      <div
        className={`rounded-2xl border px-3.5 py-2.5 text-xs ${
          hasVault
            ? 'border-emerald-300/60 bg-emerald-50 text-emerald-700 dark:border-emerald-700/40 dark:bg-emerald-900/20 dark:text-emerald-300'
            : 'border-amber-300/60 bg-amber-50 text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300'
        }`}
      >
        <p className="font-bold">
          {hasVault
            ? t('backup.destination.vaultReadyNotice')
            : t('backup.destination.vaultMissingNotice')}
        </p>
      </div>

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-surface/40 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowCustomOAuth((v) => !v)}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-bold text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/10 transition-colors"
        >
          <span className="flex items-center gap-1.5">
            <SlidersHorizontal size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('backup.destination.customOauthToggle')}</span>
          </span>
          {showCustomOAuth ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {showCustomOAuth && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border grid gap-3 md:grid-cols-2">
            <Field label={t('googleDrive.form.clientId')}>
              <input
                value={credentials.client_id || ''}
                onChange={(ev) => onCredentialsChange({ client_id: ev.target.value })}
                className={INPUT}
                placeholder={vaultClient?.client_id || t('googleDrive.form.clientIdPlaceholder')}
              />
            </Field>
            <Field label={t('googleDrive.form.clientSecret')} hint={credentials.client_secret === SECRET_MASK ? savedHint : undefined}>
              <input
                type="password"
                value={credentials.client_secret || ''}
                onChange={(ev) => onCredentialsChange({ client_secret: ev.target.value })}
                className={INPUT}
                placeholder={t('googleDrive.form.clientSecretPlaceholder')}
              />
            </Field>
            <Field label={t('googleDrive.form.accessToken')} hint={credentials.access_token === SECRET_MASK ? savedHint : undefined}>
              <input
                type="password"
                value={credentials.access_token || ''}
                onChange={(ev) => onCredentialsChange({ access_token: ev.target.value })}
                className={INPUT}
                placeholder={t('googleDrive.form.autoAcquired')}
              />
            </Field>
            <Field label={t('googleDrive.form.refreshToken')} hint={credentials.refresh_token === SECRET_MASK ? savedHint : undefined}>
              <input
                type="password"
                value={credentials.refresh_token || ''}
                onChange={(ev) => onCredentialsChange({ refresh_token: ev.target.value })}
                className={INPUT}
                placeholder={t('googleDrive.form.autoAcquired')}
              />
            </Field>
          </div>
        )}
      </div>
    </div>
  )
}

export function GoogleDriveForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.access_token && credentials.access_token !== SECRET_MASK
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <p className="rounded-2xl bg-pastel-yellow/20 px-4 py-2 text-[11px] font-semibold text-gray-500 dark:bg-dream-bg dark:text-gray-300">
        {t('googleDrive.help.scopeNote')}
      </p>
      <RootPathField
        {...props}
        storageType="google_drive"
        placeholder={t('googleDrive.form.folderIdPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled ? t('googleDrive.help.credentialsRequired') : undefined
        }
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function OneDriveForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.access_token && credentials.access_token !== SECRET_MASK
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <RootPathField
        {...props}
        storageType="onedrive"
        placeholder={t('oneDrive.form.folderIdPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled ? t('oneDrive.help.credentialsRequired') : undefined
        }
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function DropboxForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.access_token && credentials.access_token !== SECRET_MASK
  return (
    <div className="space-y-3">
      <OAuthCommonFields {...props} />
      <RootPathField
        {...props}
        storageType="dropbox"
        placeholder={t('dropbox.form.rootPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={
          browseDisabled ? t('dropbox.help.credentialsRequired') : undefined
        }
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// FTP 系
// ---------------------------------------------------------------------------
function FtpCommonFields(props: FormProps & { tls?: boolean }) {
  const { credentials, onCredentialsChange, tls } = props
  const { t } = useI18n()
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label={t('ftp.form.host')}>
        <input
          value={credentials.host || ''}
          onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
          className={INPUT}
          placeholder={t('ftp.form.hostPlaceholder')}
        />
      </Field>
      <Field label={t('ftp.form.port')} hint={tls ? t('ftp.form.portHintTls') : t('ftp.form.portHintPlain')}>
        <input
          type="number"
          value={credentials.port ?? (tls ? 21 : 21)}
          onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
          className={INPUT}
        />
      </Field>
      <Field label={t('ftp.form.username')}>
        <input
          value={credentials.username || ''}
          onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
          className={INPUT}
          placeholder={t('ftp.form.usernamePlaceholder')}
        />
      </Field>
      <Field label={t('ftp.form.password')}>
        <input
          type="password"
          value={credentials.password || ''}
          onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
          className={INPUT}
          placeholder={t('ftp.form.passwordPlaceholder')}
        />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300 md:col-span-2">
        <input
          type="checkbox"
          checked={credentials.active_mode === true}
          onChange={(ev) => onCredentialsChange({ active_mode: ev.target.checked })}
          className="h-4 w-4 accent-pink-500"
        />
        {t('ftp.form.activeMode')}
      </label>
    </div>
  )
}

export function FtpForm(props: FormProps) {
  const { credentials, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <p className="rounded-2xl bg-amber-100 px-4 py-3 text-xs font-bold text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
        <Lock size={12} className="mr-1 inline" />
        {t('ftp.form.insecureNote')}
      </p>
      <FtpCommonFields {...props} />
      <RootPathField
        {...props}
        storageType="ftp"
        placeholder={t('ftp.form.rootPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined}
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function FtpsForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !credentials.host
  return (
    <div className="space-y-3">
      <FtpCommonFields {...props} tls />
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.implicit_tls === true}
            onChange={(ev) => onCredentialsChange({ implicit_tls: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('ftp.form.implicitTls')}
        </label>
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.tls_verify !== false}
            onChange={(ev) => onCredentialsChange({ tls_verify: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('ftp.form.tlsVerify')}
        </label>
      </div>
      <RootPathField
        {...props}
        storageType="ftps"
        placeholder={t('ftp.form.rootPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined}
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function SftpForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const authMethod = credentials.auth_method || (credentials.private_key ? 'key' : 'password')
  const browseDisabled = !credentials.host || !credentials.username
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label={t('ftp.form.host')}>
          <input
            value={credentials.host || ''}
            onChange={(ev) => onCredentialsChange({ host: ev.target.value })}
            className={INPUT}
            placeholder="sftp.example.com"
          />
        </Field>
        <Field label={t('ftp.form.port')} hint={t('ftp.form.portHintSftp')}>
          <input
            type="number"
            value={credentials.port ?? 22}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
        <Field label={t('ftp.form.username')}>
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder={t('ftp.form.usernamePlaceholder')}
          />
        </Field>
        <Field label={t('sftp.form.authMethod')}>
          <select
            value={authMethod}
            onChange={(ev) => onCredentialsChange({ auth_method: ev.target.value })}
            className={INPUT}
          >
            <option value="password">{t('sftp.form.authPassword')}</option>
            <option value="key">{t('sftp.form.authKey')}</option>
          </select>
        </Field>
      </div>
      {authMethod === 'password' ? (
        <Field label={t('ftp.form.password')}>
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder={t('ftp.form.passwordPlaceholder')}
          />
        </Field>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Field label={t('sftp.form.privateKey')} hint={t('sftp.form.privateKeyHint')}>
            <textarea
              value={credentials.private_key || ''}
              onChange={(ev) => onCredentialsChange({ private_key: ev.target.value })}
              className={`${INPUT} h-28 font-mono`}
              placeholder={t('sftp.form.privateKeyPlaceholder')}
            />
          </Field>
          <div className="space-y-3">
            <Field label={t('sftp.form.passphrase')}>
              <input
                type="password"
                value={credentials.passphrase || ''}
                onChange={(ev) => onCredentialsChange({ passphrase: ev.target.value })}
                className={INPUT}
                placeholder={t('sftp.form.passphrasePlaceholder')}
              />
            </Field>
            <input
              type="file"
              accept=".pem,.key,.ppk,.txt"
              onChange={(ev) => {
                const file = ev.target.files?.[0]
                if (!file) return
                file.text().then((txt) => onCredentialsChange({ private_key: txt }))
              }}
              className="text-xs"
            />
          </div>
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          <input
            type="checkbox"
            checked={credentials.strict_host_key === true}
            onChange={(ev) => onCredentialsChange({ strict_host_key: ev.target.checked })}
            className="h-4 w-4 accent-pink-500"
          />
          {t('sftp.form.strictHostKey')}
        </label>
        <Field label={t('sftp.form.hostKey')} hint={t('sftp.form.hostKeyHint')}>
          <input
            value={credentials.host_key || ''}
            onChange={(ev) => onCredentialsChange({ host_key: ev.target.value })}
            className={INPUT}
            placeholder={t('sftp.form.hostKeyPlaceholder')}
          />
        </Field>
      </div>
      <RootPathField
        {...props}
        storageType="sftp"
        placeholder={t('sftp.form.rootPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? t('ftp.help.hostRequired') : undefined}
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

export function SmbForm(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !(credentials.server && credentials.share)
  return (
    <div className="space-y-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label={t('smb.form.server')}>
          <input
            value={credentials.server || ''}
            onChange={(ev) => onCredentialsChange({ server: ev.target.value })}
            className={INPUT}
            placeholder={t('smb.form.serverPlaceholder')}
          />
        </Field>
        <Field label={t('smb.form.share')}>
          <input
            value={credentials.share || ''}
            onChange={(ev) => onCredentialsChange({ share: ev.target.value })}
            className={INPUT}
            placeholder={t('smb.form.sharePlaceholder')}
          />
        </Field>
        <Field label={t('ftp.form.username')}>
          <input
            value={credentials.username || ''}
            onChange={(ev) => onCredentialsChange({ username: ev.target.value })}
            className={INPUT}
            placeholder={t('smb.form.usernamePlaceholder')}
          />
        </Field>
        <Field label={t('ftp.form.password')}>
          <input
            type="password"
            value={credentials.password || ''}
            onChange={(ev) => onCredentialsChange({ password: ev.target.value })}
            className={INPUT}
            placeholder={t('ftp.form.passwordPlaceholder')}
          />
        </Field>
        <Field label={t('ftp.form.port')} hint={t('ftp.form.portHintSmb')}>
          <input
            type="number"
            value={credentials.port ?? 445}
            onChange={(ev) => onCredentialsChange({ port: Number(ev.target.value) })}
            className={INPUT}
          />
        </Field>
      </div>
      <RootPathField
        {...props}
        storageType="smb"
        placeholder={t('smb.form.rootPlaceholder')}
        browseDisabled={browseDisabled}
        browseDisabledReason={browseDisabled ? t('smb.help.serverRequired') : undefined}
      />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

// ---------------------------------------------------------------------------
// Dispatcher
// ---------------------------------------------------------------------------
export function DestinationForm({ type, ...rest }: FormProps & { type: BackupStorageType }) {
  switch (type) {
    case 'local':
      return <LocalForm {...rest} />
    case 's3':
      return <S3Form {...rest} />
    case 'google_drive':
      return <GoogleDriveForm {...rest} />
    case 'onedrive':
      return <OneDriveForm {...rest} />
    case 'dropbox':
      return <DropboxForm {...rest} />
    case 'ftp':
      return <FtpForm {...rest} />
    case 'ftps':
      return <FtpsForm {...rest} />
    case 'sftp':
      return <SftpForm {...rest} />
    case 'smb':
    case 'cifs':
      return <SmbForm {...rest} />
    case 'webdav':
      return <WebDavForm {...rest} />
    default:
      return (
        <div className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-600 dark:bg-red-500/10">
          <Server size={14} className="mr-1 inline" />
          Unknown destination type: {type}
        </div>
      )
  }
}

export const STORAGE_TYPE_LABELS: Record<string, string> = {
  local: 'Local Disk',
  google_drive: 'Google Drive',
  s3: 'Amazon S3 / S3 互換',
  onedrive: 'OneDrive',
  dropbox: 'Dropbox',
  ftp: 'FTP',
  ftps: 'FTPS',
  sftp: 'SFTP',
  smb: 'SMB / CIFS',
  cifs: 'SMB / CIFS',
  webdav: 'WebDAV',
}

export function useStorageTypeLabel() {
  const { t } = useI18n()
  return (type: BackupStorageType): string =>
    translateKeySafe(t, `backup.destination.typeLabels.${type}`, STORAGE_TYPE_LABELS[type] || type)
}

export const ALL_STORAGE_TYPES: BackupStorageType[] = [
  'google_drive',
  's3',
  'onedrive',
  'dropbox',
  'ftp',
  'ftps',
  'sftp',
  'smb',
  'webdav',
]

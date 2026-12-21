'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared storage destination form primitives, Local Disk form, and S3-compatible form.
 * JA: バックアップ保存先フォーム共通プリミティブ、Local Disk フォーム、および S3 互換フォーム。
 */

import { Shield } from 'lucide-react'

import AuthStateBadge from '@/components/backup/destination/AuthStateBadge'
import S3AdvancedFields from '@/components/backup/destination/S3AdvancedFields'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { SECRET_MASK, type OAuthVaultClientInfo } from '@/lib/authState'
import type { BackupDestinationAuthState, BackupStorageType } from '@/types'

export const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

export interface FormProps {
  credentials: Record<string, any>
  onCredentialsChange: (patch: Record<string, any>) => void
  remotePath: string
  onRemotePathChange?: (path: string) => void
  onRootBrowseRequest?: () => void
  rootDisplayPath?: string
  authState?: BackupDestinationAuthState
  authHint?: string
  vaultClient?: OAuthVaultClientInfo | null
  onStartOAuth?: () => void
  onRefreshOAuth?: () => void
  onTestConnection?: () => void
  busy?: boolean
}

export function Field({
  label,
  hint,
  tooltip,
  tooltipVariant = 'default',
  children,
}: {
  label: string
  hint?: string
  tooltip?: string
  tooltipVariant?: 'default' | 'warning'
  children: React.ReactNode
}) {
  return (
    <label className="block">
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
          <span>{label}</span>
          {tooltip && <Tooltip variant={tooltipVariant} text={tooltip} />}
        </span>
        {hint ? <span className="text-[10px] text-gray-400">{hint}</span> : null}
      </div>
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
  return (
    <div className="rounded-2xl border border-dashed border-pastel-blue/40 bg-white/60 px-3 py-3 dark:border-dream-border dark:bg-dream-bg/40">
      <AuthStateBadge state={state || 'not_configured'} variant="inline" hint={hint} />
    </div>
  )
}

function maskPlaceholder(credentials: Record<string, any>, key: string, savedLabel: string): string | undefined {
  return credentials[key] ? undefined : savedLabel
}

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
    <Field label={t('backup.destination.rootLabel')} hint={helperLabelByType(storageType)}>
      <input
        value={remotePath}
        onChange={(ev) => onRemotePathChange?.(ev.target.value)}
        className={`${INPUT} flex-1 font-mono`}
        placeholder={isIdBased ? t('backup.destination.rootIdBasedPlaceholder') : placeholder || '/backups'}
      />
      {isIdBased && rootDisplayPath && (
        <p className="mt-1 text-[11px] font-semibold text-gray-500 dark:text-gray-300">
          {t('backup.destination.rootSelectedDisplay', { path: rootDisplayPath })}
        </p>
      )}
      {browseDisabled && browseDisabledReason && (
        <p className="mt-1 text-[11px] font-semibold text-amber-600">{browseDisabledReason}</p>
      )}
    </Field>
  )
}

export function LocalForm(props: FormProps) {
  const { credentials, onCredentialsChange, remotePath, onRemotePathChange, authState, authHint } = props
  const { t } = useI18n()
  return (
    <div className="space-y-3">
      <Field label={t('backup.destination.localPathLabel')} hint={t('backup.destination.localPathHint')}>
        <input value={remotePath} onChange={(ev) => onRemotePathChange?.(ev.target.value)} className={INPUT} placeholder={t('backup.destination.localPathPlaceholder')} />
      </Field>
      <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
        <input type="checkbox" checked={credentials.auto_create !== false} onChange={(ev) => onCredentialsChange({ auto_create: ev.target.checked })} className="h-4 w-4 accent-pink-500" />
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

export function S3Form(props: FormProps) {
  const { credentials, onCredentialsChange, authState, authHint } = props
  const { t } = useI18n()
  const browseDisabled = !(credentials.access_key_id && credentials.secret_access_key && credentials.bucket)
  return (
    <div className="grid gap-3 md:grid-cols-2">
      <Field label={t('s3.form.accessKeyId')}>
        <input value={credentials.access_key_id || ''} onChange={(ev) => onCredentialsChange({ access_key_id: ev.target.value })} className={INPUT} placeholder={t('s3.form.accessKeyIdPlaceholder')} />
      </Field>
      <Field label={t('s3.form.secretAccessKey')}>
        <input
          type="password"
          value={credentials.secret_access_key || ''}
          onChange={(ev) => onCredentialsChange({ secret_access_key: ev.target.value })}
          className={INPUT}
          placeholder={maskPlaceholder(credentials, 'secret_access_key', t('googleDrive.help.savedSecretPlaceholder')) ?? SECRET_MASK}
        />
      </Field>
      <Field label={t('s3.form.region')}>
        <input value={credentials.region || ''} onChange={(ev) => onCredentialsChange({ region: ev.target.value })} className={INPUT} placeholder={t('s3.form.regionPlaceholder')} />
      </Field>
      <Field label={t('s3.form.endpoint')}>
        <input value={credentials.endpoint_url || ''} onChange={(ev) => onCredentialsChange({ endpoint_url: ev.target.value })} className={INPUT} placeholder={t('s3.form.endpointPlaceholder')} />
      </Field>
      <Field label={t('s3.form.bucket')}>
        <input value={credentials.bucket || ''} onChange={(ev) => onCredentialsChange({ bucket: ev.target.value })} className={INPUT} placeholder={t('s3.form.bucketPlaceholder')} />
      </Field>
      <S3AdvancedFields credentials={credentials} onCredentialsChange={onCredentialsChange} />
      <div className="md:col-span-2">
        <RootPathField {...props} storageType="s3" placeholder={t('s3.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('s3.help.credentialsRequired') : undefined} />
      </div>
      <div className="md:col-span-2">
        <DestinationAuthFooter state={authState} hint={authHint} />
      </div>
    </div>
  )
}

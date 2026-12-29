'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One backup copy destination: its state, the next action to take, and the connection fields.
 * JA: コピー先 1 件分のカード。今の状態と次に行う操作を上に、接続の入力欄をその下に置く。
 */
import { useRef } from 'react'
import { ArrowDown, ArrowUp, Cloud, FolderOpen, KeyRound, RefreshCw, Trash2, Upload, Wifi } from 'lucide-react'
import AuthStateBadge, { ConnectionResultBadge } from '@/components/backup/destination/AuthStateBadge'
import { ALL_STORAGE_TYPES, DestinationForm, useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'
import ActionMenu from '@/components/ui/ActionMenu'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { canBrowseDestination, isOAuthType, nextActionHintKey, readCredentials, type OAuthVaultClientInfo } from '@/lib/authState'
import { translateI18nText } from '@/lib/utils'
import type { BackupDestinationAuthState, BackupStorageTarget, BackupStorageType } from '@/types'

interface Props {
  target: BackupStorageTarget
  isFirst: boolean
  isLast: boolean
  isRelaySource: boolean
  vaultClient: OAuthVaultClientInfo | null
  testing: boolean
  uploading: boolean
  signingIn: boolean
  canRefresh: boolean
  canUploadSample: boolean
  onPatch: (patch: Partial<BackupStorageTarget>, credentials?: Record<string, any>) => void
  onPath: (path: string) => void
  onMove: (delta: -1 | 1) => void
  onRemove: () => void
  onBrowse: () => void
  onTest: () => void
  onUploadSample: (file: File) => void
  onSignIn: () => void
  onRefresh: () => void
}

export default function StorageTargetCard({ target, isFirst, isLast, isRelaySource, vaultClient, testing, uploading, signingIn, canRefresh, canUploadSample, onPatch, onPath, onMove, onRemove, onBrowse, onTest, onUploadSample, onSignIn, onRefresh }: Props) {
  const { t } = useI18n()
  const typeLabel = useStorageTypeLabel()
  const fileRef = useRef<HTMLInputElement>(null)
  const credentials = readCredentials(target)
  const oauth = isOAuthType(target.storage_type)
  const authState = target.auth_state as BackupDestinationAuthState
  const hint = t(nextActionHintKey(target.storage_type, authState))
  const canBrowse = canBrowseDestination(target.storage_type, credentials, target)
  const saved = [
    target.has_client_secret && t('backup.destination.savedClientSecret'),
    target.has_access_token && t('backup.destination.savedAccessToken'),
    target.has_refresh_token && t('backup.destination.savedRefreshToken'),
  ].filter(Boolean)

  return (
    <section aria-label={target.name} className="space-y-4 rounded-3xl surface-inset p-4">
      <header className="flex flex-wrap items-center gap-2.5">
        <Cloud size={20} aria-hidden="true" className="shrink-0 text-blue-500 dark:text-dream-neon-blue" />
        <h4 className="min-w-0 break-words text-base font-extrabold text-gray-800 dark:text-white">{target.name || t('backup.storage_target')}</h4>
        {isRelaySource && <span className="rounded-full bg-pastel-pink px-2.5 text-xs font-extrabold leading-6 text-ink">{t('backup.relay_source')}</span>}
        {target.storage_type !== 'local' && <AuthStateBadge state={authState} />}
        <ConnectionResultBadge status={target.last_test_status} message={translateI18nText(target.last_test_message, t)} />
        <ActionMenu
          className="ml-auto"
          items={[
            { key: 'up', label: t('backup.destination.priorityUpTitle'), icon: ArrowUp, onSelect: () => onMove(-1), disabled: isFirst },
            { key: 'down', label: t('backup.destination.priorityDownTitle'), icon: ArrowDown, onSelect: () => onMove(1), disabled: isLast },
            { key: 'refresh', label: t('googleDrive.button.refreshToken'), icon: RefreshCw, onSelect: onRefresh, disabled: signingIn, hidden: !oauth || !canRefresh },
            { key: 'upload', label: uploading ? t('common.loading') : t('backup.destination.uploadTest'), icon: Upload, onSelect: () => fileRef.current?.click(), disabled: uploading, hidden: !canUploadSample },
            { key: 'remove', label: t('backup.destination.removeTitle'), icon: Trash2, danger: true, onSelect: onRemove },
          ]}
        />
        <input
          ref={fileRef}
          type="file"
          className="hidden"
          aria-hidden="true"
          tabIndex={-1}
          onChange={(event) => {
            const file = event.target.files?.[0]
            event.target.value = ''
            if (file) onUploadSample(file)
          }}
        />
      </header>

      <Switch checked={target.is_enabled} onChange={(is_enabled) => onPatch({ is_enabled })} label={t('backup.storage_enabled')} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('backup.destination.typeLabel')}>
          <select
            value={target.storage_type}
            onChange={(event) => onPatch({ storage_type: event.target.value as BackupStorageType, auth_state: 'not_configured', last_test_status: 'unknown', last_test_message: '' })}
            className={INPUT_CLASS}
          >
            {(ALL_STORAGE_TYPES.includes(target.storage_type) ? ALL_STORAGE_TYPES : [target.storage_type, ...ALL_STORAGE_TYPES]).map((type) => <option key={type} value={type}>{typeLabel(type)}</option>)}
          </select>
        </Field>
        <Field label={t('backup.destination.displayName')}>
          <input value={target.name} onChange={(event) => onPatch({ name: event.target.value })} className={INPUT_CLASS} placeholder={t('backup.storage_name_placeholder')} />
        </Field>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {oauth ? (
          <button type="button" onClick={onSignIn} disabled={signingIn} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <KeyRound size={17} aria-hidden="true" /> {t(authState === 'authenticated' ? 'googleDrive.button.reLogin' : 'googleDrive.button.oauthLogin')}
          </button>
        ) : (
          <button type="button" onClick={onTest} disabled={testing} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <Wifi size={17} aria-hidden="true" /> {t(testing ? 'backup.destination.testing' : 'googleDrive.button.testConnection')}
          </button>
        )}
        {target.storage_type !== 'local' && (
          <button type="button" onClick={onBrowse} disabled={!canBrowse} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            <FolderOpen size={17} aria-hidden="true" /> {t('googleDrive.button.folderSelect')}
          </button>
        )}
      </div>
      {target.last_test_message && target.last_test_status === 'failure' && (
        <p className="break-words text-sm font-medium text-red-600 dark:text-red-300">{translateI18nText(target.last_test_message, t)}</p>
      )}

      <DestinationForm
        type={target.storage_type}
        credentials={credentials}
        onCredentialsChange={(patch) => onPatch({}, patch)}
        remotePath={target.remote_path || target.root_path_or_id || ''}
        rootDisplayPath={target.root_display_path || ''}
        onRemotePathChange={onPath}
        onRootBrowseRequest={onBrowse}
        authState={authState}
        authHint={hint}
        vaultClient={vaultClient}
        busy={testing || signingIn}
      />
      {saved.length > 0 && <p className="text-sm text-gray-600 dark:text-gray-300">{[t('backup.destination.credentialsKept'), ...saved].join(t('ui.list_separator'))}</p>}
    </section>
  )
}

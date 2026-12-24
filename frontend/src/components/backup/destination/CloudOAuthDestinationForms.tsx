'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: OAuth-based cloud storage destination forms (Google Drive, OneDrive, and Dropbox).
 * JA: OAuth 連携クラウド保存先フォーム群（Google Drive / OneDrive / Dropbox）。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight, SlidersHorizontal } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { SECRET_MASK } from '@/lib/authState'

import {
  DestinationAuthFooter,
  Field,
  type FormProps,
  INPUT,
  RootPathField,
} from './DestinationFormPrimitives'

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
        className={`rounded-2xl border px-4 py-3 text-sm ${
          hasVault
            ? 'border-emerald-300/60 bg-emerald-50 text-emerald-700 dark:border-emerald-700/40 dark:bg-emerald-900/20 dark:text-emerald-300'
            : 'border-amber-300/60 bg-amber-50 text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300'
        }`}
      >
        <p className="font-semibold">
          {hasVault ? t('backup.destination.vaultReadyNotice') : t('backup.destination.vaultMissingNotice')}
        </p>
      </div>

      <div className="overflow-hidden rounded-2xl border border-pastel-blue/30 bg-white/60 dark:border-dream-border dark:bg-dream-surface/40">
        <button
          type="button"
          aria-expanded={showCustomOAuth}
          onClick={() => setShowCustomOAuth((v) => !v)}
          className="flex w-full items-center justify-between min-h-11 px-4 py-2.5 text-sm font-bold text-gray-700 transition-colors hover:bg-pastel-blue/10 dark:text-gray-200"
        >
          <span className="flex items-center gap-1.5">
            <SlidersHorizontal size={16} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('backup.destination.customOauthToggle')}</span>
          </span>
          {showCustomOAuth ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
        </button>
        {showCustomOAuth && (
          <div className="grid gap-3 border-t border-pastel-blue/20 p-3.5 pt-2 md:grid-cols-2 dark:border-dream-border">
            <Field label={t('googleDrive.form.clientId')}>
              <input value={credentials.client_id || ''} onChange={(ev) => onCredentialsChange({ client_id: ev.target.value })} className={INPUT} placeholder={vaultClient?.client_id || t('googleDrive.form.clientIdPlaceholder')} />
            </Field>
            <Field label={t('googleDrive.form.clientSecret')} hint={credentials.client_secret === SECRET_MASK ? savedHint : undefined}>
              <input type="password" value={credentials.client_secret || ''} onChange={(ev) => onCredentialsChange({ client_secret: ev.target.value })} className={INPUT} placeholder={t('googleDrive.form.clientSecretPlaceholder')} />
            </Field>
            <Field label={t('googleDrive.form.accessToken')} hint={credentials.access_token === SECRET_MASK ? savedHint : undefined}>
              <input type="password" value={credentials.access_token || ''} onChange={(ev) => onCredentialsChange({ access_token: ev.target.value })} className={INPUT} placeholder={t('googleDrive.form.autoAcquired')} />
            </Field>
            <Field label={t('googleDrive.form.refreshToken')} hint={credentials.refresh_token === SECRET_MASK ? savedHint : undefined}>
              <input type="password" value={credentials.refresh_token || ''} onChange={(ev) => onCredentialsChange({ refresh_token: ev.target.value })} className={INPUT} placeholder={t('googleDrive.form.autoAcquired')} />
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
      <p className="rounded-2xl bg-pastel-yellow/20 px-4 py-3 text-sm font-semibold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
        {t('googleDrive.help.scopeNote')}
      </p>
      <RootPathField {...props} storageType="google_drive" placeholder={t('googleDrive.form.folderIdPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('googleDrive.help.credentialsRequired') : undefined} />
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
      <RootPathField {...props} storageType="onedrive" placeholder={t('oneDrive.form.folderIdPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('oneDrive.help.credentialsRequired') : undefined} />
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
      <RootPathField {...props} storageType="dropbox" placeholder={t('dropbox.form.rootPlaceholder')} browseDisabled={browseDisabled} browseDisabledReason={browseDisabled ? t('dropbox.help.credentialsRequired') : undefined} />
      <DestinationAuthFooter state={authState} hint={authHint} />
    </div>
  )
}

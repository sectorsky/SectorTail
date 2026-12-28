'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Connections to outside services: shared Discord connections, cloud storage for backups, and file access by SFTP.
 * JA: 外部サービスとの接続。全サーバー共通の Discord、バックアップ用のクラウド、SFTP でのファイル操作を設定する。
 */
import { useSyncExternalStore, type Dispatch, type SetStateAction } from 'react'
import { RefreshCw } from 'lucide-react'
import ApiKeysCard from '@/components/admin/settings/ApiKeysCard'
import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import { Setting } from '@/components/server/settings/SettingFocus'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CopyField from '@/components/ui/CopyField'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { OAuthClientInfo, SftpStatusInfo } from '@/hooks/useAdminSettings'
import { cn, translateI18nText } from '@/lib/utils'

const OAUTH_PROVIDERS = [
  { key: 'google_drive', label: 'Google Drive', guideKey: 'settings.oauth_section.guide_google' },
  { key: 'onedrive', label: 'OneDrive', guideKey: 'settings.oauth_section.guide_onedrive' },
  { key: 'dropbox', label: 'Dropbox', guideKey: 'settings.oauth_section.guide_dropbox' },
] as const

type OAuthDrafts = Record<string, { client_id: string; client_secret: string }>

interface Props {
  canWriteSettings: boolean
  oauthClients: OAuthClientInfo[]
  oauthDrafts: OAuthDrafts
  setOauthDrafts: Dispatch<SetStateAction<OAuthDrafts>>
  oauthBusy: string
  onSaveOauthClient: (provider: string) => Promise<void>
  onRequestDeleteOauthClient: (provider: string) => void
  sftpStatus: SftpStatusInfo | null
  sftpRestarting: boolean
  onRefreshSftpStatus: () => Promise<void>
  onRequestRestartSftp: () => void
}

const noSubscription = () => () => {}

export default function AdminIntegrationsSettingsTab({
  canWriteSettings, oauthClients, oauthDrafts, setOauthDrafts, oauthBusy, onSaveOauthClient, onRequestDeleteOauthClient,
  sftpStatus, sftpRestarting, onRefreshSftpStatus, onRequestRestartSftp,
}: Props) {
  const { t } = useI18n()
  const origin = useSyncExternalStore(noSubscription, () => window.location.origin, () => '')
  const host = useSyncExternalStore(noSubscription, () => window.location.hostname, () => '')

  const sftpDisabled = sftpStatus?.enabled === false
  const sftpState = !sftpStatus ? 'loading' : sftpDisabled ? 'disabled_badge' : sftpStatus.running ? 'running' : 'stopped'
  const sftpError = sftpStatus?.last_error && !(sftpDisabled && sftpStatus.last_error === 'i18n:sftp.disabled') ? sftpStatus.last_error : ''
  // EN: "0.0.0.0" means every address of this computer, which nobody can type into a client.
  // JA: 0.0.0.0 は「このパソコンのすべてのアドレス」を意味し、接続先としては入力できない。
  const sftpHost = sftpStatus?.host && !['0.0.0.0', '::'].includes(sftpStatus.host) ? sftpStatus.host : host
  const sftpFacts = [
    [t('settings.sftp_host'), sftpHost || '—'],
    [t('settings.sftp_port'), String(sftpStatus?.port ?? '—')],
    [t('settings.sftp_auth_label'), t('settings.sftp_auth')],
    [t('settings.sftp_host_keys'), sftpStatus?.host_keys_loaded ? t('common.yes') : t('common.no')],
  ]

  return (
    <div className="space-y-5">
      <Setting id="discord">
        <section className="card-puffy p-5 sm:p-6"><DiscordCredentialsPanel scope="global" /></section>
      </Setting>

      <ApiKeysCard />

      <Setting id="oauth">
        <SectionCard title={t('settings.oauth_section.title')} description={t('settings.oauth_section.description')}>
          <CopyField label={t('settings.oauth_section.redirect_uri_label')} value={`${origin}/oauth/callback`} />
          <div className="space-y-3">
            {OAUTH_PROVIDERS.map(({ key, label, guideKey }) => {
              const registered = oauthClients.find((client) => client.provider === key)
              const draft = oauthDrafts[key] || { client_id: '', client_secret: '' }
              const edit = (patch: Partial<typeof draft>) => setOauthDrafts((current) => ({ ...current, [key]: { ...draft, ...patch } }))
              const locked = oauthBusy === key || !canWriteSettings
              return (
                <AdvancedSection key={key} title={label} contents={[registered?.has_client_secret ? t('settings.oauth_section.registered') : t('settings.oauth_section.not_registered')]}>
                  <p className="text-sm text-gray-600 dark:text-gray-300">{t(guideKey)}</p>
                  <div className="grid gap-4 md:grid-cols-2">
                    <Field label={t('settings.oauth_section.client_id')}>
                      <input type="text" value={draft.client_id} disabled={!canWriteSettings} onChange={(event) => edit({ client_id: event.target.value })} className={INPUT_CLASS} />
                    </Field>
                    <Field label={t('settings.oauth_section.client_secret')} hint={registered ? t('settings.oauth_section.client_secret_keep') : undefined}>
                      <input type="password" autoComplete="new-password" value={draft.client_secret} disabled={!canWriteSettings} onChange={(event) => edit({ client_secret: event.target.value })} className={INPUT_CLASS} />
                    </Field>
                  </div>
                  <div className="flex flex-wrap gap-2.5">
                    <button type="button" disabled={locked} onClick={() => void onSaveOauthClient(key)} className="btn-puffy min-h-11 px-6 text-sm disabled:opacity-50">{t('settings.oauth_section.save')}</button>
                    {registered && <button type="button" disabled={locked} onClick={() => onRequestDeleteOauthClient(key)} className="btn-plain min-h-11 px-5 text-sm text-red-600 disabled:opacity-50 dark:text-red-300">{t('settings.oauth_section.delete')}</button>}
                  </div>
                </AdvancedSection>
              )
            })}
          </div>
        </SectionCard>
      </Setting>

      <SectionCard
        title={t('settings.sftp_section')}
        description={t('settings.sftp_desc')}
        actions={
          <button type="button" onClick={() => void onRefreshSftpStatus()} aria-label={t('settings.sftp_refresh')} title={t('settings.sftp_refresh')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-3">
            <RefreshCw size={17} aria-hidden="true" />
          </button>
        }
      >
        <p className="flex items-center gap-2.5 text-base font-bold text-gray-800 dark:text-white">
          <span aria-hidden="true" className={cn('h-3 w-3 rounded-full', sftpState === 'running' ? 'bg-green-500' : sftpState === 'stopped' ? 'bg-red-500' : 'bg-gray-400')} />
          {t(`settings.sftp_${sftpState}`)}
        </p>
        <RuntimeSettingField name="SFTP_ENABLED" />
        {sftpError && <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-bold text-red-700 dark:bg-red-900/30 dark:text-red-200">{t('settings.sftp_last_error')}: {translateI18nText(sftpError, t)}</p>}
        <div className="grid gap-5 md:grid-cols-2">
          <RuntimeSettingField name="SFTP_HOST" />
          <RuntimeSettingField name="SFTP_PORT" />
        </div>
        {!sftpDisabled && (
          <>
            <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
              {sftpFacts.map(([label, value]) => (
                <div key={label}>
                  <dt className="text-xs font-bold text-gray-600 dark:text-gray-300">{label}</dt>
                  <dd className="select-all break-all text-base font-bold text-gray-800 dark:text-white">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('settings.sftp_mfa_note')}</p>
          </>
        )}
        <button
          type="button"
          onClick={onRequestRestartSftp}
          disabled={sftpRestarting || !canWriteSettings || sftpDisabled}
          title={sftpDisabled ? t('sftp.disabled') : undefined}
          className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:cursor-not-allowed disabled:opacity-50"
        >
          <RefreshCw size={16} aria-hidden="true" className={sftpRestarting ? 'animate-spin' : ''} /> {t('settings.sftp_restart')}
        </button>
      </SectionCard>
    </div>
  )
}

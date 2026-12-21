'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Integrations tab for Admin Settings covering Discord webhooks, Cloud OAuth clients, and SFTP service.
 * JA: 管理者設定の「外部連携」タブ（Discord Webhook・クラウド OAuth クライアント保管庫・SFTP サービス制御）。
 */

import { type Dispatch, type SetStateAction, useState, useSyncExternalStore } from 'react'
import { ChevronDown, ChevronRight, Copy, HelpCircle, Link, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'

import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import { useI18n } from '@/contexts/I18nContext'
import type { OAuthClientInfo, SftpStatusInfo } from '@/hooks/useAdminSettings'
import { translateI18nText } from '@/lib/utils'

const OAUTH_PROVIDERS = ['google_drive', 'onedrive', 'dropbox'] as const
const OAUTH_PROVIDER_LABELS: Record<string, string> = {
  google_drive: 'Google Drive',
  onedrive: 'OneDrive',
  dropbox: 'Dropbox',
}

interface Props {
  canWriteSettings: boolean
  oauthClients: OAuthClientInfo[]
  oauthDrafts: Record<string, { client_id: string; client_secret: string }>
  setOauthDrafts: Dispatch<SetStateAction<Record<string, { client_id: string; client_secret: string }>>>
  oauthBusy: string
  onSaveOauthClient: (provider: string) => Promise<void>
  onRequestDeleteOauthClient: (provider: string) => void
  sftpStatus: SftpStatusInfo | null
  sftpRestarting: boolean
  onRefreshSftpStatus: () => Promise<void>
  onRequestRestartSftp: () => void
}

const noopSubscribe = () => () => {}

function useBrowserHost() {
  const origin = useSyncExternalStore(
    noopSubscribe,
    () => window.location.origin,
    () => '',
  )
  const host = useSyncExternalStore(
    noopSubscribe,
    () => window.location.hostname || 'your-server-ip',
    () => 'your-server-ip',
  )
  return { origin, host }
}

export default function AdminIntegrationsSettingsTab({
  canWriteSettings,
  oauthClients,
  oauthDrafts,
  setOauthDrafts,
  oauthBusy,
  onSaveOauthClient,
  onRequestDeleteOauthClient,
  sftpStatus,
  sftpRestarting,
  onRefreshSftpStatus,
  onRequestRestartSftp,
}: Props) {
  const { t } = useI18n()
  const [showOauthGuide, setShowOauthGuide] = useState(false)
  const { origin, host } = useBrowserHost()
  const redirectUri = origin ? `${origin}/oauth/callback` : '/oauth/callback'

  const copyRedirectUri = async () => {
    try {
      await navigator.clipboard.writeText(redirectUri)
      toast.success(t('settings.oauth_section.redirect_uri_copied'))
    } catch {
      toast.error(t('common.error'))
    }
  }

  return (
    <div className="space-y-6">
      <div className="card-puffy p-6">
        <DiscordCredentialsPanel scope="global" />
      </div>

      <div className="card-puffy p-6">
        <h2 className="mb-2 text-xl font-black text-gray-800 dark:text-white">{t('settings.oauth_section.title')}</h2>
        <p className="mb-3 text-sm text-gray-500 dark:text-gray-400">{t('settings.oauth_section.description')}</p>

        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-3.5 py-2.5 dark:border-dream-border dark:bg-dream-bg/50">
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-black text-gray-600 dark:text-gray-300">{t('settings.oauth_section.redirect_uri_label')}</p>
            <p className="truncate font-mono text-xs text-gray-700 dark:text-gray-200">{redirectUri}</p>
          </div>
          <button
            type="button" onClick={() => void copyRedirectUri()}
            className="btn-puffy inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700"
          >
            <Copy size={12} /> {t('settings.oauth_section.copy_redirect_uri')}
          </button>
        </div>

        <div className="mb-4 overflow-hidden rounded-2xl border border-pastel-pink/35 bg-pastel-pink/5 dark:border-dream-border dark:bg-dream-bg/50">
          <button
            type="button"
            onClick={() => setShowOauthGuide((v) => !v)}
            className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-bold text-gray-700 hover:bg-pastel-pink/10 dark:text-gray-200"
          >
            <span className="flex items-center gap-1.5">
              <HelpCircle size={13} className="text-pastel-pink dark:text-dream-neon-pink" />
              <span>{t('settings.oauth_section.guide_toggle')}</span>
            </span>
            {showOauthGuide ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
          {showOauthGuide && (
            <ul className="list-inside list-disc space-y-1.5 border-t border-pastel-pink/20 px-4 py-3 text-xs leading-relaxed text-gray-600 dark:border-dream-border dark:text-gray-300">
              <li>{t('settings.oauth_section.guide_google')}</li>
              <li>{t('settings.oauth_section.guide_onedrive')}</li>
              <li>{t('settings.oauth_section.guide_dropbox')}</li>
            </ul>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {OAUTH_PROVIDERS.map((provider) => {
            const registered = oauthClients.find((c) => c.provider === provider)
            const draft = oauthDrafts[provider] || { client_id: '', client_secret: '' }
            return (
              <div key={provider} className="flex min-w-0 flex-col justify-between space-y-2 rounded-2xl border border-pastel-blue/25 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-bg/60">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-bold text-gray-700 dark:text-white">{OAUTH_PROVIDER_LABELS[provider]}</p>
                  <span className={`text-xs font-bold ${registered?.has_client_secret ? 'text-green-600 dark:text-green-400' : 'text-gray-400 dark:text-gray-500'}`}>
                    {registered?.has_client_secret ? t('settings.oauth_section.registered') : t('settings.oauth_section.not_registered')}
                  </span>
                </div>
                <input
                  type="text" value={draft.client_id} disabled={!canWriteSettings}
                  onChange={(e) => setOauthDrafts((prev) => ({ ...prev, [provider]: { ...draft, client_id: e.target.value } }))}
                  placeholder={t('settings.oauth_section.client_id')}
                  className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-mono text-sm text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
                <input
                  type="password" value={draft.client_secret} disabled={!canWriteSettings}
                  onChange={(e) => setOauthDrafts((prev) => ({ ...prev, [provider]: { ...draft, client_secret: e.target.value } }))}
                  placeholder={`${t('settings.oauth_section.client_secret')} ${t('settings.oauth_section.client_secret_keep')}`}
                  className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-mono text-sm text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
                <div className="flex gap-2">
                  <button
                    type="button" onClick={() => void onSaveOauthClient(provider)} disabled={oauthBusy === provider || !canWriteSettings}
                    className="btn-puffy flex-1 rounded-2xl px-4 py-2 text-sm font-bold text-gray-800 disabled:opacity-50"
                  >
                    {t('settings.oauth_section.save')}
                  </button>
                  {registered && (
                    <button
                      type="button" onClick={() => onRequestDeleteOauthClient(provider)} disabled={oauthBusy === provider || !canWriteSettings}
                      className="btn-puffy-danger rounded-2xl px-4 py-2 text-sm font-bold text-white disabled:opacity-50"
                    >
                      {t('settings.oauth_section.delete')}
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      <div className="card-puffy p-6">
        {(() => {
          const sftpDisabled = sftpStatus?.enabled === false
          const showLastError =
            Boolean(sftpStatus?.last_error) && !(sftpDisabled && sftpStatus?.last_error === 'i18n:sftp.disabled')
          return (
            <>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="mb-2 flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
                    <Link size={22} className="text-pastel-blue" /> {t('settings.sftp_section')}
                  </h2>
                  <p className="text-sm text-gray-500 dark:text-gray-400">{t('settings.sftp_desc')}</p>
                </div>
                <button type="button" onClick={() => void onRefreshSftpStatus()} className="rounded-xl p-2 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg" title={t('common.refresh')}>
                  <RefreshCw size={16} />
                </button>
              </div>
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/5 px-4 py-3 dark:border-dream-border dark:bg-dream-bg/40">
                <div className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-200">
                  <span
                    className={`h-3 w-3 rounded-full ${
                      sftpDisabled ? 'bg-gray-400' : sftpStatus?.running ? 'bg-emerald-400' : 'bg-red-400'
                    }`}
                  />
                  {sftpStatus
                    ? sftpDisabled
                      ? t('settings.sftp_disabled_badge')
                      : sftpStatus.running
                        ? t('settings.sftp_running')
                        : t('settings.sftp_stopped')
                    : t('settings.sftp_loading')}
                </div>
                <button
                  type="button"
                  onClick={onRequestRestartSftp}
                  disabled={sftpRestarting || !canWriteSettings || sftpDisabled}
                  title={sftpDisabled ? t('sftp.disabled') : undefined}
                  className="btn-puffy inline-flex items-center gap-2 px-3 py-2 text-xs font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <RefreshCw size={13} className={sftpRestarting ? 'animate-spin' : ''} /> {t('settings.sftp_restart')}
                </button>
              </div>
              {sftpDisabled && (
                <p className="mt-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-3 py-2 text-xs font-semibold text-gray-600 dark:border-dream-border dark:bg-dream-bg/40 dark:text-gray-300">
                  {t('settings.sftp_disabled_hint')}
                </p>
              )}
              {showLastError && sftpStatus?.last_error && (
                <p className="mt-3 rounded-2xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-600 dark:border-red-900/40 dark:bg-red-900/20 dark:text-red-300">
                  {t('settings.sftp_last_error')}: {translateI18nText(sftpStatus.last_error, t)}
                </p>
              )}
              <div className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1 rounded-2xl bg-gray-950 p-4 font-mono text-sm text-green-400 sm:grid-cols-2">
                <p>{t('settings.sftp_host')}: {sftpStatus?.host || host}</p>
                <p>{t('settings.sftp_port')}: {sftpStatus?.port ?? '—'}</p>
                <p>{t('settings.sftp_protocol')}</p>
                <p>{t('settings.sftp_auth')}</p>
                <p>{t('settings.sftp_host_keys')}: {sftpStatus?.host_keys_loaded ? t('common.yes') : t('common.no')}</p>
              </div>
            </>
          )
        })()}
      </div>
    </div>
  )
}

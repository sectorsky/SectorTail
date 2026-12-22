'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Integrations & RCON settings tab organizing chat relay/webhooks cleanly with collapsible setup guides and advanced credential sets.
 * JA: 連携・RCONタブ。チャット中継・Webhook の標準設定に加え、設定ガイドおよび詳細資格情報セットを段階的開示で整理する。
 */

import { useCallback, useRef, useState } from 'react'
import { ChevronDown, ChevronRight, Globe, HelpCircle, Info, KeyRound, RefreshCw, Shield } from 'lucide-react'

import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import ServerDiscordChatRelayCard from '@/components/server/settings/ServerDiscordChatRelayCard'
import ServerDiscordEventNotificationsCard from '@/components/server/settings/ServerDiscordEventNotificationsCard'
import ServerDiscordSettingsSection from '@/components/server/settings/ServerDiscordSettingsSection'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import { isSafeHttpUrl, ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'
import { isProxyServerType } from '@/lib/serverTypes'
import { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  form: ServerSettingsForm
  savedServerType: string
  rconPasswordSet: boolean
  rconRegenerating: boolean
  webhookTesting: boolean
  canUpdateServer: boolean
  canManageDiscord: boolean
  isDirty: boolean
  saving: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onRegenerateRcon: () => void
  onTestWebhook: () => void
  onSave: () => void
  onDiscard: () => void
  onCredentialsMutated?: () => void
}

/**
 * EN: Render standard RCON/WebMap/Discord Relay controls and collapsible advanced credential sets.
 * JA: 標準の RCON / Webマップ / Discord 中継設定と、折りたたみ式の詳細資格情報セット管理を描画する。
 */
export default function ServerIntegrationsSettingsTab({
  server,
  form,
  savedServerType,
  rconPasswordSet,
  rconRegenerating,
  webhookTesting,
  canUpdateServer,
  canManageDiscord,
  isDirty,
  saving,
  onChangeForm,
  onRegenerateRcon,
  onTestWebhook,
  onSave,
  onDiscard,
  onCredentialsMutated,
}: Props) {
  const { t } = useI18n()
  const isBedrockType = savedServerType === 'bedrock'
  const isProxyType = isProxyServerType(savedServerType)
  const [showBotGuide, setShowBotGuide] = useState(false)
  const [showCredentials, setShowCredentials] = useState(false)
  const [credRefreshEpoch, setCredRefreshEpoch] = useState(0)
  const credentialsPanelRef = useRef<HTMLDivElement | null>(null)
  const autoExpandedRef = useRef(false)
  const handleLoadedCount = useCallback((count: number) => {
    if (!autoExpandedRef.current && count > 0) {
      autoExpandedRef.current = true
      setShowCredentials(true)
    }
  }, [])
  const handleOpenCredentialsPanel = useCallback(() => {
    setShowCredentials(true)
    if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        credentialsPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      })
    }
  }, [])
  const handleCredsMutated = useCallback(() => {
    setCredRefreshEpoch((n) => n + 1)
    onCredentialsMutated?.()
  }, [onCredentialsMutated])

  return (
    <div className="space-y-6">
      <div className="space-y-6">
        {isBedrockType || isProxyType ? (
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
              <KeyRound size={20} className="text-pastel-blue" /> {t('servers.settings.rcon_section')}
            </h2>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              {isBedrockType
                ? t('servers.settings.rcon_bedrock_unavailable')
                : t('servers.settings.rcon_proxy_unavailable')}
            </p>
          </div>
        ) : (
          <div className="card-puffy p-6 space-y-4">
            <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
              <KeyRound size={20} className="text-pastel-blue" /> {t('servers.settings.rcon_section')}
            </h2>
            <div className="flex items-start gap-2.5 p-3 rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg/60 border border-pastel-blue/25 dark:border-dream-border text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
              <Info size={15} className="text-pastel-blue dark:text-dream-neon-blue shrink-0 mt-0.5" />
              <span>{t('servers.settings.rcon_explainer')}</span>
            </div>

            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="rcon-enabled"
                checked={form.rcon_enabled}
                onChange={(e) => onChangeForm({ rcon_enabled: e.target.checked })}
                disabled={!canUpdateServer}
                className="w-4 h-4 cursor-pointer disabled:opacity-60"
              />
              <label htmlFor="rcon-enabled" className="text-sm font-bold text-gray-700 dark:text-white">
                {t('servers.settings.rcon_enabled')}
              </label>
            </div>

            <div className="grid grid-cols-1 items-start gap-4 md:grid-cols-2">
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.rcon_port}
                  onChange={(e) => onChangeForm({ rcon_port: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={t('server_settings.rcon_port_default_placeholder')}
                  className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
                />
              </div>

              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_password')}
                </label>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-mono text-gray-500 dark:text-gray-300 flex-1">
                    {rconPasswordSet ? '••••••••' : '—'}
                  </span>
                  <button
                    type="button"
                    onClick={onRegenerateRcon}
                    disabled={rconRegenerating || !canUpdateServer}
                    className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl btn-puffy text-gray-800 dark:text-dream-bg font-bold text-xs disabled:opacity-50"
                  >
                    <RefreshCw size={12} className={rconRegenerating ? 'animate-spin' : ''} />
                    {t('servers.settings.rcon_regenerate')}
                  </button>
                </div>
                <p className="text-xs text-gray-400 mt-1">{t('servers.settings.rcon_note_plain')}</p>
                <p className="text-xs text-amber-500 mt-0.5">{t('servers.settings.rcon_restart_note')}</p>
              </div>
            </div>
          </div>
        )}

        <div className="card-puffy p-6 space-y-6">
          <div className="space-y-3">
            <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
              <Globe size={20} className="text-pastel-blue" /> {t('server_settings.dynmap_title')}
            </h2>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.dynmap_url')}
              </label>
              <input
                value={form.dynmap_url}
                onChange={(e) => onChangeForm({ dynmap_url: e.target.value })}
                disabled={!canUpdateServer}
                placeholder="http://your-server:8123"
                className={SETTINGS_INPUT_CLS + ' disabled:opacity-60'}
              />
              {form.dynmap_url && isSafeHttpUrl(form.dynmap_url) && (
                <a
                  href={form.dynmap_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-pastel-blue hover:underline mt-1.5 inline-block font-semibold"
                >
                  {t('server_settings.dynmap_open')}
                </a>
              )}
            </div>
          </div>

          <ServerDiscordSettingsSection
            server={server}
            serverId={server.id}
            botTokenConfigured={Boolean(server.discord_bot_token_set)}
            form={form}
            webhookTesting={webhookTesting}
            canUpdateServer={canUpdateServer}
            canManageDiscord={canManageDiscord}
            credRefreshEpoch={credRefreshEpoch}
            onChangeForm={onChangeForm}
            onTestWebhook={onTestWebhook}
            onOpenCredentialsPanel={handleOpenCredentialsPanel}
          />

          <div className="rounded-2xl border border-pastel-pink/35 dark:border-dream-border bg-pastel-pink/10 dark:bg-dream-bg/50 overflow-hidden">
            <button
              type="button"
              onClick={() => setShowBotGuide((v) => !v)}
              className="w-full px-4 py-3 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-pink/15 transition-colors"
            >
              <span className="flex items-center gap-2">
                <HelpCircle size={14} className="text-pastel-pink dark:text-dream-neon-pink" />
                <span>{t('server_settings.discord_setup_guide_title')}</span>
              </span>
              {showBotGuide ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
            </button>
            {showBotGuide && (
              <ol className="px-5 pb-4 pt-2 border-t border-pastel-pink/25 dark:border-dream-border list-decimal list-inside space-y-1.5 text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
                <li>{t('server_settings.discord_setup_guide_step1')}</li>
                <li>{t('server_settings.discord_setup_guide_step2')}</li>
                <li>{t('server_settings.discord_setup_guide_step3')}</li>
                <li>{t('server_settings.discord_setup_guide_step4')}</li>
              </ol>
            )}
          </div>
        </div>

        <ServerDiscordChatRelayCard
          server={server}
          config={form.discord_config}
          disabled={!canUpdateServer}
          onChange={(discord_config) => onChangeForm({ discord_config })}
        />

        <ServerDiscordEventNotificationsCard
          server={server}
          config={form.discord_config}
          disabled={!canUpdateServer}
          onChange={(discord_config) => onChangeForm({ discord_config })}
        />

        <ServerSettingsTabFooter
          isDirty={isDirty}
          saving={saving}
          canSave={canUpdateServer}
          saveLabel={t('server_settings.save_changes_btn')}
          onSave={onSave}
          onDiscard={onDiscard}
        />
      </div>

      <ServerSettingsSectionDivider
        title={t('server_settings.immediate_tools_section_title')}
        subtitle={t('server_settings.immediate_tools_section_desc')}
        badgeLabel={t('server_settings.instant_apply_badge')}
      />

      <div ref={credentialsPanelRef} className="card-puffy overflow-hidden">
        <button
          type="button"
          onClick={() => setShowCredentials((v) => !v)}
          className="w-full px-6 py-4 flex items-center justify-between text-sm font-black text-gray-800 dark:text-white hover:bg-pastel-blue/10 dark:hover:bg-dream-bg/40 transition-colors"
        >
          <span className="flex items-center gap-2">
            <Shield size={16} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('server_settings.advanced_discord_creds_toggle')}</span>
          </span>
          {showCredentials ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
        </button>
        <div
          className={
            showCredentials
              ? 'p-6 pt-3 border-t border-pastel-blue/25 dark:border-dream-border'
              : 'hidden'
          }
          aria-hidden={!showCredentials}
        >
          <DiscordCredentialsPanel
            scope="server"
            serverId={server.id}
            onLoadedCount={handleLoadedCount}
            onMutated={handleCredsMutated}
          />
        </div>
      </div>
    </div>
  )
}

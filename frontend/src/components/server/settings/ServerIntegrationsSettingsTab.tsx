'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Integrations & RCON settings tab organizing chat relay/webhooks cleanly with collapsible setup guides and advanced credential sets.
 * JA: 連携・RCONタブ。チャット中継・Webhook の標準設定に加え、設定ガイドおよび詳細接続情報を段階的開示で整理する。
 */

import { useCallback, useRef, useState } from 'react'
import { KeyRound, Map, RefreshCw } from 'lucide-react'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import ServerDiscordChatRelayCard from '@/components/server/settings/ServerDiscordChatRelayCard'
import ServerDiscordEventNotificationsCard from '@/components/server/settings/ServerDiscordEventNotificationsCard'
import ServerDiscordSettingsSection from '@/components/server/settings/ServerDiscordSettingsSection'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { isSafeHttpUrl, type ServerSettingsForm } from '@/lib/serverSettings'
import { isProxyServerType } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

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
  const [showCredentials, setShowCredentials] = useState(false)
  const [credRefreshEpoch, setCredRefreshEpoch] = useState(0)
  const credentialsPanelRef = useRef<HTMLDivElement | null>(null)
  const handleOpenCredentialsPanel = useCallback(() => {
    // EN: Switched off first, so the area opens again even if the user has closed it. JA: 利用者が閉じたあとでも開き直せるよう、いったんオフにする。
    setShowCredentials(false)
    window.requestAnimationFrame(() => {
      setShowCredentials(true)
      credentialsPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }, [])
  const handleCredsMutated = useCallback(() => {
    setCredRefreshEpoch((n) => n + 1)
    onCredentialsMutated?.()
  }, [onCredentialsMutated])

  return (
    <div className="space-y-6">
      <div className="space-y-6">
        <Setting id="discord">
          <SectionCard title={t('server_settings.discord_title')} description={t('server_settings.discord_desc')}>
            <AdvancedSection title={t('server_settings.discord_setup_guide_title')} contents={[]}>
              <ol className="list-inside list-decimal space-y-1.5 text-sm text-gray-700 dark:text-gray-200">
                {[1, 2, 3, 4].map((step) => <li key={step}>{t(`server_settings.discord_setup_guide_step${step}`)}</li>)}
              </ol>
            </AdvancedSection>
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
          </SectionCard>
        </Setting>
        <ServerDiscordEventNotificationsCard server={server} config={form.discord_config} disabled={!canUpdateServer} onChange={(discord_config) => onChangeForm({ discord_config })} />
        <ServerDiscordChatRelayCard server={server} config={form.discord_config} disabled={!canUpdateServer} onChange={(discord_config) => onChangeForm({ discord_config })} />

        <Setting id="map">
          <SectionCard title={t('server_settings.dynmap_title')} icon={Map} description={t('server_settings.dynmap_desc')}>
            <Field label={t('server_settings.dynmap_url')}>
              <input value={form.dynmap_url} onChange={(e) => onChangeForm({ dynmap_url: e.target.value })} disabled={!canUpdateServer} placeholder="http://localhost:8123" className={INPUT_CLASS} />
            </Field>
            {form.dynmap_url && isSafeHttpUrl(form.dynmap_url) && (
              <a href={form.dynmap_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-10 items-center text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">{t('server_settings.dynmap_open')}</a>
            )}
          </SectionCard>
        </Setting>

        {isBedrockType || isProxyType ? (
          <p className="text-sm text-gray-600 dark:text-gray-300">{t(isBedrockType ? 'servers.settings.rcon_bedrock_unavailable' : 'servers.settings.rcon_proxy_unavailable')}</p>
        ) : (
          <AdvancedSettings ids={['rcon']} title={t('servers.settings.rcon_section')} contents={[t('servers.settings.rcon_explainer')]}>
            <Setting id="rcon" className="space-y-4">
              <p className="flex items-start gap-2.5 text-sm text-gray-600 dark:text-gray-300"><KeyRound size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('servers.settings.rcon_explainer')}</p>
              <Switch checked={form.rcon_enabled} onChange={(rcon_enabled) => onChangeForm({ rcon_enabled })} disabled={!canUpdateServer} label={t('servers.settings.rcon_enabled')} description={t('servers.settings.rcon_restart_note')} />
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label={t('servers.settings.rcon_port')}>
                  <input type="number" min={1} max={65535} value={form.rcon_port} onChange={(e) => onChangeForm({ rcon_port: e.target.value })} disabled={!canUpdateServer} placeholder={t('server_settings.rcon_port_default_placeholder')} className={INPUT_CLASS} />
                </Field>
                <div>
                  <p className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{t('servers.settings.rcon_password')}</p>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-base text-gray-700 dark:text-gray-200">{rconPasswordSet ? '••••••••' : '—'}</span>
                    <button type="button" onClick={onRegenerateRcon} disabled={rconRegenerating || !canUpdateServer} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
                      <RefreshCw size={16} aria-hidden="true" className={rconRegenerating ? 'animate-spin' : undefined} /> {t('servers.settings.rcon_regenerate')}
                    </button>
                  </div>
                  <p className="mt-1.5 text-sm text-gray-600 dark:text-gray-300">{t('servers.settings.rcon_note_plain')}</p>
                </div>
              </div>
            </Setting>
          </AdvancedSettings>
        )}

        <ServerSettingsTabFooter isDirty={isDirty} saving={saving} canSave={canUpdateServer} saveLabel={t('server_settings.save_changes_btn')} onSave={onSave} onDiscard={onDiscard} />
      </div>

      <ServerSettingsSectionDivider title={t('server_settings.immediate_tools_section_title')} subtitle={t('server_settings.immediate_tools_section_desc')} />
      <div ref={credentialsPanelRef}>
        <AdvancedSection title={t('server_settings.advanced_discord_creds_toggle')} contents={[t('server_settings.discord_creds_hint')]} forceOpen={showCredentials}>
          <DiscordCredentialsPanel scope="server" serverId={server.id} onMutated={handleCredsMutated} />
        </AdvancedSection>
      </div>
    </div>
  )
}

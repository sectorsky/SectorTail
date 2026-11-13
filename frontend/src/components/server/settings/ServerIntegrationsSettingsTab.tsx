'use client'

/**
 * EN: Integrations & RCON settings tab covering RCON, Dynmap/BlueMap URL, Discord webhook/bot settings, and server credentials.
 * JA: 連携・RCONタブ。RCON設定、Dynmap/BlueMap URL、Discord通知設定、およびサーバー資格情報パネルを管理する。
 */

import { Bell, Globe, KeyRound, RefreshCw } from 'lucide-react'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import ServerSettingsSectionDivider from '@/components/server/settings/ServerSettingsSectionDivider'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import {
  isSafeHttpUrl,
  ServerSettingsForm,
  SETTINGS_INPUT_CLS,
  SETTINGS_PINK_INPUT_CLS,
} from '@/lib/serverSettings'
import { isProxyServerType } from '@/lib/serverTypes'
import { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  form: ServerSettingsForm
  savedServerType: string
  rconPasswordSet: boolean
  rconRegenerating: boolean
  webhookUrl: string
  webhookTesting: boolean
  canUpdateServer: boolean
  canManageDiscord: boolean
  isDirty: boolean
  saving: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onChangeWebhookUrl: (url: string) => void
  onRegenerateRcon: () => void
  onTestWebhook: () => void
  onSave: () => void
  onDiscard: () => void
}

export default function ServerIntegrationsSettingsTab({
  server,
  form,
  savedServerType,
  rconPasswordSet,
  rconRegenerating,
  webhookUrl,
  webhookTesting,
  canUpdateServer,
  canManageDiscord,
  isDirty,
  saving,
  onChangeForm,
  onChangeWebhookUrl,
  onRegenerateRcon,
  onTestWebhook,
  onSave,
  onDiscard,
}: Props) {
  const { t } = useI18n()
  const isBedrockType = savedServerType === 'bedrock'
  const isProxyType = isProxyServerType(savedServerType)

  return (
    <div className="space-y-6">
      {/* EN: Scope sticky save bar strictly to integration form cards above Discord credentials.
          JA: 追従型保存バーの適用範囲を上部の連携フォームカード群のみに限定する。 */}
      <div className="space-y-6">
        {/* EN: RCON configuration card (Java Edition servers only).
            JA: RCON 設定カード（Java版通常サーバーのみ有効）。 */}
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
        )}

        {/* EN: Web map (Dynmap / BlueMap) & legacy Discord channel/token settings card.
            JA: Webマップ (Dynmap / BlueMap) およびチャンネル・Webhookテスト設定カード。 */}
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

          <div className="pt-4 border-t border-pastel-blue/25 dark:border-dream-border/60 space-y-4">
            <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
              <Bell size={20} className="text-pastel-pink" /> {t('server_settings.discord_title')}
            </h2>

            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_bot_token')}
              </label>
              <input
                type="password"
                value={form.discord_bot_token}
                onChange={(e) => onChangeForm({ discord_bot_token: e.target.value })}
                disabled={!canUpdateServer}
                placeholder={t('server_settings.discord_bot_placeholder')}
                className={SETTINGS_PINK_INPUT_CLS + ' text-sm disabled:opacity-60'}
              />
            </div>

            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_channel')}
              </label>
              <input
                value={form.discord_channel_id}
                onChange={(e) => onChangeForm({ discord_channel_id: e.target.value })}
                disabled={!canUpdateServer}
                placeholder="123456789012345678"
                className={SETTINGS_PINK_INPUT_CLS + ' disabled:opacity-60'}
              />
            </div>

            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_webhook')}
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  value={webhookUrl}
                  onChange={(e) => onChangeWebhookUrl(e.target.value)}
                  disabled={!canManageDiscord}
                  placeholder="https://discord.com/api/webhooks/..."
                  className={SETTINGS_PINK_INPUT_CLS + ' flex-1 text-sm disabled:opacity-60'}
                />
                <button
                  type="button"
                  onClick={onTestWebhook}
                  disabled={!webhookUrl.trim() || webhookTesting || !canManageDiscord}
                  className="px-4 py-2.5 btn-puffy btn-puffy-pink text-gray-800 dark:text-dream-bg font-bold text-sm rounded-2xl disabled:opacity-50 shrink-0"
                >
                  {t('server_settings.webhook_test')}
                </button>
              </div>
            </div>
          </div>
        </div>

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

      <div className="card-puffy p-6">
        <DiscordCredentialsPanel scope="server" serverId={server.id} />
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server Discord bot lifecycle, webhook testing, auto-start policy, chat relay, and role RBAC controls.
 * JA: サーバー単位の Discord Bot 起動制御、Webhook テスト、自動起動モード、チャット中継、および権限ロール設定セクション。
 */

import { useCallback, useEffect, useState } from 'react'
import { Bell, Play, RefreshCw, Square } from 'lucide-react'
import toast from 'react-hot-toast'
import Tooltip from '@/components/Tooltip'
import DiscordBotTokenSourceField from '@/components/discord/DiscordBotTokenSourceField'
import { useI18n } from '@/contexts/I18nContext'
import { useBotCredentialOptions } from '@/hooks/useBotCredentialOptions'
import { discordApi } from '@/lib/api'
import {
  ServerSettingsForm,
  SETTINGS_INPUT_CLS,
  SETTINGS_PINK_INPUT_CLS,
} from '@/lib/serverSettings'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'
import { DiscordBotStatus, MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  serverId: string
  botTokenConfigured: boolean
  form: ServerSettingsForm
  webhookTesting: boolean
  canUpdateServer: boolean
  canManageDiscord: boolean
  credRefreshEpoch?: number
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onTestWebhook: () => void
  onOpenCredentialsPanel?: () => void
}

export default function ServerDiscordSettingsSection({
  server,
  serverId,
  botTokenConfigured,
  form,
  webhookTesting,
  canUpdateServer,
  canManageDiscord,
  credRefreshEpoch = 0,
  onChangeForm,
  onTestWebhook,
  onOpenCredentialsPanel,
}: Props) {
  const { t } = useI18n()
  const [botStatus, setBotStatus] = useState<DiscordBotStatus | null>(null)
  const [botBusy, setBotBusy] = useState(false)
  const botCreds = useBotCredentialOptions(serverId, credRefreshEpoch, true)
  const selectedCred =
    form.discord_bot_token_mode === 'credential'
      ? botCreds.options.find((c) => c.id === form.discord_bot_credential_id) || null
      : null
  const channelPlaceholder = selectedCred?.default_channel_id || '123456789012345678'

  const refreshStatus = useCallback(async () => {
    try {
      const res = await discordApi.status(serverId)
      setBotStatus(res.data as DiscordBotStatus)
    } catch {
      setBotStatus(null)
    }
  }, [serverId])

  useEffect(() => {
    void refreshStatus()
  }, [refreshStatus])

  const handleBotAction = async (action: 'start' | 'stop') => {
    if (botBusy || !canManageDiscord) return
    setBotBusy(true)
    try {
      if (action === 'start') {
        const res = await discordApi.startBot(serverId)
        if (res.data?.error) {
          toast.error(extractErrorMessage({ response: { data: { detail: res.data.error } } }, t('server_settings.discord_bot_action_error'), t))
        } else {
          toast.success(t('server_settings.discord_bot_started'))
        }
      } else {
        await discordApi.stopBot(serverId)
        toast.success(t('server_settings.discord_bot_stopped'))
      }
      await refreshStatus()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('server_settings.discord_bot_action_error'), t))
    } finally {
      setBotBusy(false)
    }
  }

  const effectiveStatus = botStatus?.status || (botStatus?.running ? 'running' : 'stopped')
  const badgeClasses =
    effectiveStatus === 'running'
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-900/30 dark:text-emerald-300 dark:border-emerald-700/50'
      : effectiveStatus === 'starting'
        ? 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-900/30 dark:text-sky-300 dark:border-sky-700/50'
        : effectiveStatus === 'error'
          ? 'bg-red-50 text-red-700 border-red-200 dark:bg-red-900/30 dark:text-red-300 dark:border-red-700/50'
          : 'bg-gray-100 text-gray-600 border-gray-200 dark:bg-dream-bg dark:text-gray-300 dark:border-dream-border'

  return (
    <div className="pt-4 border-t border-pastel-blue/25 dark:border-dream-border/60 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
          <Bell size={20} className="text-pastel-pink" /> {t('server_settings.discord_title')}
        </h2>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold border shadow-soft ${badgeClasses}`}
          >
            {t(`server_settings.discord_status_${effectiveStatus}`)}
            {botStatus?.user ? ` (${botStatus.user})` : ''}
          </span>
          <button
            type="button"
            onClick={() => void refreshStatus()}
            disabled={botBusy}
            aria-label={t('common.refresh')}
            className="p-2 rounded-xl border border-pastel-pink/30 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-gray-600 dark:text-gray-300 hover:bg-pastel-pink/15 dark:hover:bg-pastel-pink/10 disabled:opacity-50"
          >
            <RefreshCw size={14} className={botBusy ? 'animate-spin' : ''} />
          </button>
          <button
            type="button"
            onClick={() => void handleBotAction(effectiveStatus === 'running' || effectiveStatus === 'starting' ? 'stop' : 'start')}
            disabled={botBusy || !canManageDiscord || (!botTokenConfigured && effectiveStatus === 'stopped')}
            className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl btn-puffy btn-puffy-pink text-gray-800 dark:text-dream-bg font-bold text-xs disabled:opacity-50"
          >
            {effectiveStatus === 'running' || effectiveStatus === 'starting' ? (
              <>
                <Square size={12} /> {t('server_settings.discord_bot_stop_btn')}
              </>
            ) : (
              <>
                <Play size={12} /> {t('server_settings.discord_bot_start_btn')}
              </>
            )}
          </button>
        </div>
      </div>

      {botStatus?.status === 'error' && botStatus.last_error && (
        <div className="p-3 rounded-2xl border border-red-200 dark:border-red-700/40 bg-red-50 dark:bg-red-900/20 text-xs font-semibold text-red-700 dark:text-red-300">
          {translateI18nText(botStatus.last_error, t)}
        </div>
      )}

      <DiscordBotTokenSourceField
        mode={form.discord_bot_token_mode}
        credentialId={form.discord_bot_credential_id}
        directToken={form.discord_bot_token}
        clearDirectToken={form.clear_discord_bot_token}
        directTokenConfigured={server.discord_bot_token_source === 'direct' && Boolean(server.discord_bot_token_set)}
        linkedCredentialName={server.discord_bot_credential_name}
        linkedCredentialEnabled={server.discord_bot_credential_enabled}
        options={botCreds.options}
        loadingOptions={botCreds.loading}
        disabled={!canUpdateServer}
        showServerPanelShortcut={true}
        inputClassName={SETTINGS_PINK_INPUT_CLS}
        onChangeMode={(discord_bot_token_mode) =>
          onChangeForm({ discord_bot_token_mode, clear_discord_bot_token: false })
        }
        onChangeCredentialId={(discord_bot_credential_id) => onChangeForm({ discord_bot_credential_id })}
        onChangeDirectToken={(discord_bot_token) => onChangeForm({ discord_bot_token })}
        onChangeClearDirectToken={(clear_discord_bot_token) => onChangeForm({ clear_discord_bot_token })}
        onOpenCredentialsPanel={onOpenCredentialsPanel}
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
            <span>{t('server_settings.discord_channel')}</span>
            <Tooltip text={t('server_settings.discord_channel_tip')} />
          </label>
          <input
            value={form.discord_channel_id}
            onChange={(e) => onChangeForm({ discord_channel_id: e.target.value })}
            disabled={!canUpdateServer}
            placeholder={channelPlaceholder}
            className={SETTINGS_PINK_INPUT_CLS + ' disabled:opacity-60'}
          />
        </div>

        <div>
          <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
            <span>{t('server_settings.discord_auto_start_mode')}</span>
            <Tooltip text={t('server_settings.discord_auto_start_mode_tip')} />
          </label>
          <select
            value={form.discord_auto_start_mode}
            onChange={(e) =>
              onChangeForm({
                discord_auto_start_mode: e.target.value as 'backend_boot' | 'server_lifecycle' | 'manual',
              })
            }
            disabled={!canUpdateServer}
            className={SETTINGS_INPUT_CLS + ' text-sm font-semibold disabled:opacity-60'}
          >
            <option value="backend_boot">{t('server_settings.discord_mode_backend_boot')}</option>
            <option value="server_lifecycle">{t('server_settings.discord_mode_server_lifecycle')}</option>
            <option value="manual">{t('server_settings.discord_mode_manual')}</option>
          </select>
        </div>
      </div>

      <div>
        <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
          <span>{t('server_settings.discord_webhook')}</span>
          <Tooltip text={t('server_settings.discord_webhook_tip')} />
        </label>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            value={form.discord_webhook_url}
            onChange={(e) => onChangeForm({ discord_webhook_url: e.target.value })}
            disabled={!canUpdateServer}
            placeholder="https://discord.com/api/webhooks/..."
            className={SETTINGS_PINK_INPUT_CLS + ' flex-1 text-sm disabled:opacity-60'}
          />
          <button
            type="button"
            onClick={onTestWebhook}
            disabled={!form.discord_webhook_url.trim() || webhookTesting || !canManageDiscord}
            className="px-4 py-2.5 btn-puffy btn-puffy-pink text-gray-800 dark:text-dream-bg font-bold text-sm rounded-2xl disabled:opacity-50 shrink-0"
          >
            {t('server_settings.webhook_test')}
          </button>
        </div>
      </div>

      <div className="flex items-start gap-3 p-3.5 rounded-2xl bg-pastel-pink/10 dark:bg-dream-bg/60 border border-pastel-pink/25 dark:border-dream-border">
        <input
          type="checkbox"
          id="discord-chat-relay"
          checked={form.discord_chat_relay_enabled}
          onChange={(e) => onChangeForm({ discord_chat_relay_enabled: e.target.checked })}
          disabled={!canUpdateServer}
          className="w-4 h-4 mt-0.5 cursor-pointer disabled:opacity-60"
        />
        <div>
          <div className="flex items-center gap-1.5">
            <label htmlFor="discord-chat-relay" className="text-sm font-bold text-gray-700 dark:text-white cursor-pointer">
              {t('server_settings.discord_chat_relay_enabled')}
            </label>
            <Tooltip text={t('server_settings.discord_chat_relay_tip')} />
          </div>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
            {t('server_settings.discord_chat_relay_hint')}
          </p>
        </div>
      </div>

      <div>
        <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
          <span>{t('server_settings.discord_allowed_role_ids')}</span>
          <Tooltip text={t('server_settings.discord_allowed_role_ids_tip')} />
        </label>
        <input
          value={form.discord_allowed_role_ids}
          onChange={(e) => onChangeForm({ discord_allowed_role_ids: e.target.value })}
          disabled={!canUpdateServer}
          placeholder="123456789012345678, 987654321098765432"
          className={SETTINGS_PINK_INPUT_CLS + ' font-mono text-sm disabled:opacity-60'}
        />
        <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
          {t('server_settings.discord_allowed_role_ids_hint')}
        </p>
      </div>
    </div>
  )
}

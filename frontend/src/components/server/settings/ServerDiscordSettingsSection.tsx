'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server Discord bot lifecycle, webhook testing, auto-start policy, chat relay, and role RBAC controls.
 * JA: サーバー単位の Discord Bot 起動制御、Webhook テスト、自動起動モード、チャット中継、および権限ロール設定セクション。
 */

import { useCallback, useEffect, useState } from 'react'
import { Play, RefreshCw, Square } from 'lucide-react'
import toast from 'react-hot-toast'
import DiscordBotTokenSourceField from '@/components/discord/DiscordBotTokenSourceField'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useBotCredentialOptions } from '@/hooks/useBotCredentialOptions'
import { discordApi } from '@/lib/api'
import {
  ServerSettingsForm,
} from '@/lib/serverSettings'
import { cn, extractErrorMessage, translateI18nText } from '@/lib/utils'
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
  const active = effectiveStatus === 'running' || effectiveStatus === 'starting'
  const dot = effectiveStatus === 'running' ? 'bg-emerald-500' : effectiveStatus === 'starting' ? 'bg-sky-500' : effectiveStatus === 'error' ? 'bg-red-500' : 'bg-gray-400'

  return (
    <div className="space-y-5">
      <Field label={t('server_settings.discord_webhook')} hint={t('server_settings.discord_webhook_tip')}>
        <span className="flex flex-col gap-2.5 sm:flex-row">
          <input value={form.discord_webhook_url} onChange={(e) => onChangeForm({ discord_webhook_url: e.target.value })} disabled={!canUpdateServer} placeholder="https://discord.com/api/webhooks/..." className={cn(INPUT_CLASS, 'flex-1 tabular-nums text-sm')} />
          <button type="button" onClick={onTestWebhook} disabled={!form.discord_webhook_url.trim() || webhookTesting || !canManageDiscord} className="btn-plain min-h-11 shrink-0 px-4 text-sm disabled:opacity-50">{t('server_settings.webhook_test')}</button>
        </span>
      </Field>

      <section className="space-y-4 border-t border-pastel-blue/40 pt-5 dark:border-dream-border">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('server_settings.discord_bot_title')}</h3>
          <span className="flex items-center gap-2 text-sm font-bold text-gray-700 dark:text-gray-200">
            <span aria-hidden="true" className={cn('h-2.5 w-2.5 rounded-full', dot)} />
            {t(`server_settings.discord_status_${effectiveStatus}`)}{botStatus?.user ? ` (${botStatus.user})` : ''}
          </span>
          <div className="ml-auto flex items-center gap-2">
            <button type="button" onClick={() => void refreshStatus()} disabled={botBusy} aria-label={t('common.refresh')} title={t('common.refresh')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center disabled:opacity-50">
              <RefreshCw size={17} aria-hidden="true" className={botBusy ? 'animate-spin' : undefined} />
            </button>
            <button type="button" onClick={() => void handleBotAction(active ? 'stop' : 'start')} disabled={botBusy || !canManageDiscord || (!botTokenConfigured && effectiveStatus === 'stopped')} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
              {active ? <Square size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />} {t(active ? 'server_settings.discord_bot_stop_btn' : 'server_settings.discord_bot_start_btn')}
            </button>
          </div>
        </div>
        {botStatus?.status === 'error' && botStatus.last_error && (
          <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm font-medium text-red-700 dark:bg-red-500/10 dark:text-red-200">{translateI18nText(botStatus.last_error, t)}</p>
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
          inputClassName={INPUT_CLASS}
          onChangeMode={(discord_bot_token_mode) => onChangeForm({ discord_bot_token_mode, clear_discord_bot_token: false })}
          onChangeCredentialId={(discord_bot_credential_id) => onChangeForm({ discord_bot_credential_id })}
          onChangeDirectToken={(discord_bot_token) => onChangeForm({ discord_bot_token })}
          onChangeClearDirectToken={(clear_discord_bot_token) => onChangeForm({ clear_discord_bot_token })}
          onOpenCredentialsPanel={onOpenCredentialsPanel}
        />
        <Field label={t('server_settings.discord_channel')} hint={t('server_settings.discord_channel_tip')}>
          <input value={form.discord_channel_id} onChange={(e) => onChangeForm({ discord_channel_id: e.target.value })} disabled={!canUpdateServer} placeholder={channelPlaceholder} className={cn(INPUT_CLASS, 'tabular-nums text-sm')} />
        </Field>
        <Switch checked={form.discord_chat_relay_enabled} onChange={(discord_chat_relay_enabled) => onChangeForm({ discord_chat_relay_enabled })} disabled={!canUpdateServer} label={t('server_settings.discord_chat_relay_enabled')} description={t('server_settings.discord_chat_relay_hint')} />
        <AdvancedSection contents={[t('server_settings.discord_auto_start_mode'), t('server_settings.discord_allowed_role_ids')]}>
          <Field label={t('server_settings.discord_auto_start_mode')} hint={t('server_settings.discord_auto_start_mode_tip')}>
            <select value={form.discord_auto_start_mode} onChange={(e) => onChangeForm({ discord_auto_start_mode: e.target.value as ServerSettingsForm['discord_auto_start_mode'] })} disabled={!canUpdateServer} className={INPUT_CLASS}>
              <option value="backend_boot">{t('server_settings.discord_mode_backend_boot')}</option>
              <option value="server_lifecycle">{t('server_settings.discord_mode_server_lifecycle')}</option>
              <option value="manual">{t('server_settings.discord_mode_manual')}</option>
            </select>
          </Field>
          <Field label={t('server_settings.discord_allowed_role_ids')} hint={t('server_settings.discord_allowed_role_ids_hint')}>
            <input value={form.discord_allowed_role_ids} onChange={(e) => onChangeForm({ discord_allowed_role_ids: e.target.value })} disabled={!canUpdateServer} placeholder="123456789012345678, 987654321098765432" className={cn(INPUT_CLASS, 'tabular-nums text-sm')} />
          </Field>
        </AdvancedSection>
      </section>
    </div>
  )
}

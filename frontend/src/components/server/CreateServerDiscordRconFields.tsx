'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible RCON, metrics retention, Dynmap, and Discord webhook accordion panels for server creation.
 * JA: サーバー作成モーダル向けの RCON・メトリクス保持/外部マップ・Discord 連携の折りたたみ詳細パネル。
 */

import { ChevronDown, ChevronRight } from 'lucide-react'
import DiscordBotTokenSourceField from '@/components/discord/DiscordBotTokenSourceField'
import { useI18n } from '@/contexts/I18nContext'
import { useBotCredentialOptions } from '@/hooks/useBotCredentialOptions'
import type { CreateServerFormState } from '@/lib/createServerPayload'

interface Props {
  form: CreateServerFormState
  setForm: React.Dispatch<React.SetStateAction<CreateServerFormState>>
  isBedrock: boolean
  isProxy: boolean
  inputClassName: string
  openPanels: Record<string, boolean>
  onTogglePanel: (key: string) => void
}

export default function CreateServerDiscordRconFields({
  form,
  setForm,
  isBedrock,
  isProxy,
  inputClassName,
  openPanels,
  onTogglePanel,
}: Props) {
  const { t } = useI18n()
  const botCreds = useBotCredentialOptions(null, 0, Boolean(openPanels.discord))

  return (
    <>
      {!isBedrock && !isProxy && (
        <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
          <button
            type="button"
            onClick={() => onTogglePanel('rcon')}
            className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
          >
            <span>{t('servers.adv_section_rcon')}</span>
            {openPanels.rcon ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
          {openPanels.rcon && (
            <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-3">
              <label className="flex items-center justify-between gap-2 text-xs font-bold text-gray-700 dark:text-gray-200 cursor-pointer">
                <span>{t('server_settings.rcon_enabled_label')}</span>
                <input
                  type="checkbox"
                  checked={Boolean(form.rcon_enabled)}
                  onChange={(e) => setForm((f) => ({ ...f, rcon_enabled: e.target.checked }))}
                  className="w-4 h-4 rounded accent-pastel-blue"
                />
              </label>
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.rcon_port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.rcon_port || ''}
                  onChange={(e) => setForm((f) => ({ ...f, rcon_port: e.target.value }))}
                  placeholder="25575"
                  disabled={!form.rcon_enabled}
                  className={`${inputClassName} disabled:opacity-50`}
                />
              </div>
            </div>
          )}
        </div>
      )}

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
        <button
          type="button"
          onClick={() => onTogglePanel('telemetry')}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
        >
          <span>{t('servers.adv_section_metrics_map')}</span>
          {openPanels.telemetry ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {openPanels.telemetry && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.metrics_retention_days')}
              </label>
              <input
                type="number"
                min={0}
                max={3650}
                value={form.metrics_retention_days || ''}
                onChange={(e) => setForm((f) => ({ ...f, metrics_retention_days: e.target.value }))}
                placeholder={t('servers.metrics_retention_placeholder')}
                className={inputClassName}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.dynmap_url')}
              </label>
              <input
                type="url"
                value={form.dynmap_url || ''}
                onChange={(e) => setForm((f) => ({ ...f, dynmap_url: e.target.value }))}
                placeholder="https://map.example.com"
                className={inputClassName}
              />
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 overflow-hidden">
        <button
          type="button"
          onClick={() => onTogglePanel('discord')}
          className="w-full px-3.5 py-2.5 flex items-center justify-between text-xs font-black text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/50"
        >
          <span>{t('servers.adv_section_discord')}</span>
          {openPanels.discord ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </button>
        {openPanels.discord && (
          <div className="p-3.5 pt-2 border-t border-pastel-blue/20 dark:border-dream-border/50 space-y-3">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.discord_webhook_url')}
              </label>
              <input
                type="url"
                value={form.discord_webhook_url || ''}
                onChange={(e) => setForm((f) => ({ ...f, discord_webhook_url: e.target.value }))}
                placeholder="https://discord.com/api/webhooks/..."
                className={inputClassName}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.discord_channel_id')}
                </label>
                <input
                  value={form.discord_channel_id || ''}
                  onChange={(e) => setForm((f) => ({ ...f, discord_channel_id: e.target.value }))}
                  placeholder="123456789012345678"
                  className={inputClassName}
                />
              </div>
              <div>
                <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                  {t('server_settings.discord_auto_start_mode')}
                </label>
                <select
                  value={form.discord_auto_start_mode || 'backend_boot'}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      discord_auto_start_mode: e.target.value as 'backend_boot' | 'server_lifecycle' | 'manual',
                    }))
                  }
                  className={inputClassName}
                >
                  <option value="backend_boot">{t('server_settings.discord_mode_backend_boot')}</option>
                  <option value="server_lifecycle">{t('server_settings.discord_mode_server_lifecycle')}</option>
                  <option value="manual">{t('server_settings.discord_mode_manual')}</option>
                </select>
              </div>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('server_settings.discord_allowed_role_ids')}
              </label>
              <input
                value={form.discord_allowed_role_ids || ''}
                onChange={(e) => setForm((f) => ({ ...f, discord_allowed_role_ids: e.target.value }))}
                placeholder="roleId1,roleId2"
                className={inputClassName}
              />
            </div>
            <DiscordBotTokenSourceField
              mode={form.discord_bot_token_mode || 'direct'}
              credentialId={form.discord_bot_credential_id || ''}
              directToken={form.discord_bot_token || ''}
              options={botCreds.options}
              loadingOptions={botCreds.loading}
              inputClassName={inputClassName}
              compact={true}
              onChangeMode={(discord_bot_token_mode) =>
                setForm((f) => ({ ...f, discord_bot_token_mode }))
              }
              onChangeCredentialId={(discord_bot_credential_id) =>
                setForm((f) => ({ ...f, discord_bot_credential_id }))
              }
              onChangeDirectToken={(discord_bot_token) =>
                setForm((f) => ({ ...f, discord_bot_token }))
              }
            />
            <label className="flex items-center justify-between gap-2 text-xs font-bold text-gray-700 dark:text-gray-200 cursor-pointer">
              <span>{t('server_settings.discord_chat_relay')}</span>
              <input
                type="checkbox"
                checked={form.discord_chat_relay_enabled !== false}
                onChange={(e) => setForm((f) => ({ ...f, discord_chat_relay_enabled: e.target.checked }))}
                className="w-4 h-4 rounded accent-pastel-blue"
              />
            </label>
          </div>
        )}
      </div>
    </>
  )
}

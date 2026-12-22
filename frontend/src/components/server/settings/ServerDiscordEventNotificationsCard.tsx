'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server Discord lifecycle event notification editor with responsive workspace and per-field variable insertion.
 * JA: レスポンシブ編集・プレビューと項目別変数挿入を備えたイベント別 Discord 通知設定カード。
 */

import { useState } from 'react'
import { BellRing } from 'lucide-react'

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  createDefaultDiscordTemplate,
  SERVER_DISCORD_EVENT_KEYS,
} from '@/lib/discordHelpers'
import type {
  MinecraftServer,
  ServerDiscordCustomizationConfig,
  ServerDiscordEventKey,
  ServerDiscordEventRule,
} from '@/types'

interface Props {
  server: MinecraftServer
  config: ServerDiscordCustomizationConfig
  disabled: boolean
  onChange: (next: ServerDiscordCustomizationConfig) => void
}

export default function ServerDiscordEventNotificationsCard({
  server,
  config,
  disabled,
  onChange,
}: Props) {
  const { t } = useI18n()
  const [selectedEvent, setSelectedEvent] = useState<ServerDiscordEventKey>('start')

  const currentRule: ServerDiscordEventRule = config.events[selectedEvent] ?? {
    enabled: true,
    allow_mentions: false,
    use_custom_template: false,
    template: createDefaultDiscordTemplate(),
  }

  const serverIconUrl = server.has_custom_icon ? `/api/servers/${server.id}/icon` : null

  const updateRule = (patch: Partial<ServerDiscordEventRule>) => {
    onChange({
      ...config,
      events: {
        ...config.events,
        [selectedEvent]: { ...currentRule, ...patch },
      },
    })
  }

  return (
    <div className="card-puffy space-y-4 p-4 sm:p-6">
      <div>
        <h3 className="flex items-center gap-2 text-base font-black text-gray-800 sm:text-lg dark:text-white">
          <BellRing size={18} className="shrink-0 text-pastel-blue dark:text-dream-neon-blue" />
          <span>{t('discord_ui.events_title')}</span>
        </h3>
        <p className="text-xs text-gray-500 dark:text-gray-400">
          {t('discord_ui.events_desc')}
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5 sm:gap-2">
        {SERVER_DISCORD_EVENT_KEYS.map((key) => {
          const rule = config.events[key]
          const isOn = rule?.enabled ?? true
          const active = selectedEvent === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => setSelectedEvent(key)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-bold transition sm:px-3 ${
                active
                  ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                  : 'border-pastel-blue/25 bg-white/70 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  isOn ? 'bg-green-400' : 'bg-gray-300 dark:bg-gray-600'
                }`}
              />
              <span>{t(`discord_event.label.${key}`)}</span>
            </button>
          )
        })}
      </div>

      <div className="space-y-4 rounded-2xl border border-pastel-blue/30 bg-white/40 p-3 sm:p-4 dark:border-dream-border dark:bg-dream-bg/40">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <label className="flex items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
            <input
              type="checkbox"
              disabled={disabled}
              checked={currentRule.enabled}
              onChange={(e) => updateRule({ enabled: e.target.checked })}
            />
            <span>{t('discord_ui.event_enabled_label')}</span>
          </label>

          <label className="flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
            <input
              type="checkbox"
              disabled={disabled || !currentRule.enabled}
              checked={currentRule.allow_mentions}
              onChange={(e) => updateRule({ allow_mentions: e.target.checked })}
            />
            <span>{t('discord_ui.field_allow_mentions')}</span>
            <Tooltip variant="warning" text={t('discord_ui.field_allow_mentions_tip')} />
          </label>

          <label className="flex items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
            <input
              type="checkbox"
              disabled={disabled || !currentRule.enabled}
              checked={currentRule.use_custom_template}
              onChange={(e) => updateRule({ use_custom_template: e.target.checked })}
            />
            <span>{t('discord_ui.event_use_custom_tpl')}</span>
          </label>
        </div>

        {!currentRule.use_custom_template ? (
          <p className="rounded-xl bg-pastel-blue/10 px-3 py-2 text-xs text-gray-600 dark:bg-dream-surface dark:text-gray-300">
            {t('discord_ui.event_default_note')}
          </p>
        ) : (
          <div className={currentRule.enabled ? '' : 'opacity-50'}>
            <DiscordResponsiveWorkspace
              editor={
                <div className="space-y-3">
                  <DiscordTemplateBar
                    category="server_event"
                    serverId={server.id}
                    currentTemplate={currentRule.template}
                    disabled={disabled || !currentRule.enabled}
                    onApply={(tpl) => updateRule({ template: tpl })}
                  />
                  <DiscordMessageEditorFields
                    value={currentRule.template}
                    placeholderContext="server_event"
                    disabled={disabled || !currentRule.enabled}
                    showWebhookPersona={true}
                    showAllowMentions={false}
                    onChange={(template) => updateRule({ template })}
                  />
                </div>
              }
              previewProps={{
                context: 'server_event',
                template: { ...currentRule.template, allow_mentions: currentRule.allow_mentions },
                serverName: server.display_name || server.name,
                serverType: server.server_type,
                mcVersion: server.bedrock_version || server.mc_version,
                serverPort: server.port,
                serverIconUrl,
              }}
            />
          </div>
        )}
      </div>
    </div>
  )
}

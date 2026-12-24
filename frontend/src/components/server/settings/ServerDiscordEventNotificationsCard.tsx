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
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'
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
    <SectionCard title={t('discord_ui.events_title')} icon={BellRing} description={t('discord_ui.events_desc')}>
      <div role="tablist" aria-label={t('discord_ui.events_title')} className="flex flex-wrap gap-2">
        {SERVER_DISCORD_EVENT_KEYS.map((key) => {
          const isOn = config.events[key]?.enabled ?? true
          return (
            <button key={key} type="button" role="tab" aria-selected={selectedEvent === key} onClick={() => setSelectedEvent(key)} className={cn('inline-flex min-h-10 items-center gap-2 px-3.5 text-sm', selectedEvent === key ? 'btn-puffy' : 'btn-plain')}>
              <span title={t(isOn ? 'common.on' : 'common.off')} className={cn('h-2.5 w-2.5 rounded-full', isOn ? 'bg-emerald-500' : 'bg-gray-400')}><span className="sr-only">{t(isOn ? 'common.on' : 'common.off')}</span></span>
              {t(`discord_event.label.${key}`)}
            </button>
          )
        })}
      </div>

      <div className="space-y-4 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
        <Switch checked={currentRule.enabled} onChange={(enabled) => updateRule({ enabled })} disabled={disabled} label={t('discord_ui.event_enabled_label')} />
        <Switch checked={currentRule.use_custom_template} onChange={(use_custom_template) => updateRule({ use_custom_template })} disabled={disabled || !currentRule.enabled} label={t('discord_ui.event_use_custom_tpl')} />
        <Switch checked={currentRule.allow_mentions} onChange={(allow_mentions) => updateRule({ allow_mentions })} disabled={disabled || !currentRule.enabled} label={t('discord_ui.field_allow_mentions')} description={t('discord_ui.field_allow_mentions_tip')} />

        {!currentRule.use_custom_template ? (
          <p className="text-sm text-gray-600 dark:text-gray-300">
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
    </SectionCard>
  )
}

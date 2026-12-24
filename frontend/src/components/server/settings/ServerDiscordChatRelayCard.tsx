'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server bidirectional Discord chat relay customization card with responsive workspace and explained variable pickers.
 * JA: レスポンシブ編集・プレビューと説明付き変数ピッカーを備えたサーバー単位の双方向 Discord チャット中継カード。
 */

import { useRef, useState } from 'react'

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordPlaceholderInsertButton from '@/components/discord/DiscordPlaceholderInsertButton'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import Tooltip from '@/components/Tooltip'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'
import {
  DISCORD_TO_MC_COLORS,
  DISCORD_TO_MC_PLACEHOLDER_DEFS,
  expandPreviewText,
  insertTextAtCaret,
} from '@/lib/discordHelpers'
import type {
  MinecraftServer,
  ServerDiscordCustomizationConfig,
  ServerDiscordToMcColor,
} from '@/types'

interface Props {
  server: MinecraftServer
  config: ServerDiscordCustomizationConfig
  disabled: boolean
  onChange: (next: ServerDiscordCustomizationConfig) => void
}

export default function ServerDiscordChatRelayCard({
  server,
  config,
  disabled,
  onChange,
}: Props) {
  const { t } = useI18n()
  const [direction, setDirection] = useState<'mc_to_discord' | 'discord_to_mc'>('mc_to_discord')
  const toMcInputRef = useRef<HTMLInputElement | null>(null)

  const mcToDiscord = config.mc_to_discord
  const discordToMc = config.discord_to_mc
  const serverIconUrl = server.has_custom_icon ? `/api/servers/${server.id}/icon` : null

  const updateMcToDiscord = (patch: Partial<ServerDiscordCustomizationConfig['mc_to_discord']>) =>
    onChange({ ...config, mc_to_discord: { ...mcToDiscord, ...patch } })

  const updateDiscordToMc = (patch: Partial<ServerDiscordCustomizationConfig['discord_to_mc']>) =>
    onChange({ ...config, discord_to_mc: { ...discordToMc, ...patch } })

  const handleInsertDiscordToMc = (token: string) => {
    const el = toMcInputRef.current
    const { nextValue, nextCursor } = insertTextAtCaret(el, discordToMc.format_template, token)
    updateDiscordToMc({ format_template: nextValue })
    if (el && typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        try {
          el.focus()
          el.setSelectionRange(nextCursor, nextCursor)
        } catch {
          // EN: Ignore focus errors if input unmounted.
          // JA: アンマウント済み入力へのフォーカス例外は無視する。
        }
      })
    }
  }

  const activeColorHex =
    DISCORD_TO_MC_COLORS.find((c) => c.value === discordToMc.color)?.hex ?? '#55FFFF'
  const toMcPreview = expandPreviewText(discordToMc.format_template, {
    author: 'steve_dc',
    display_name: 'Steve',
    role: 'Member',
    channel: 'minecraft',
    message: 'Hello server!',
    attachments: '',
  })

  return (
    <AdvancedSection title={t('discord_ui.chat_relay_title')} contents={[t('discord_ui.chat_relay_desc')]}>
      <SegmentedTabs label={t('discord_ui.chat_relay_title')} value={direction} onChange={setDirection} options={(['mc_to_discord', 'discord_to_mc'] as const).map((key) => ({ key, label: t(`discord_ui.relay_tab_${key}`) }))} className="w-full sm:w-auto" />

      {direction === 'mc_to_discord' ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
                <span>{t('discord_ui.relay_mode_label')}</span>
                <Tooltip text={t('discord_ui.relay_mode_tip')} />
              </label>
              <select
                value={mcToDiscord.mode}
                disabled={disabled}
                onChange={(e) =>
                  updateMcToDiscord({
                    mode: e.target.value as 'plain' | 'embed' | 'webhook_persona',
                  })
                }
                className={INPUT_CLASS}
              >
                <option value="plain">{t('discord_ui.relay_mode_plain')}</option>
                <option value="embed">{t('discord_ui.relay_mode_embed')}</option>
                <option value="webhook_persona">{t('discord_ui.relay_mode_webhook_persona')}</option>
              </select>
            </div>

            <div>
              <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
                <span>{t('discord_ui.relay_avatar_style_label')}</span>
                <Tooltip text={t('discord_ui.relay_avatar_style_tip')} />
              </label>
              <select
                value={mcToDiscord.avatar_style}
                disabled={disabled}
                onChange={(e) =>
                  updateMcToDiscord({ avatar_style: e.target.value as '2d' | '3d' })
                }
                className={INPUT_CLASS}
              >
                <option value="2d">{t('discord_ui.relay_avatar_2d')}</option>
                <option value="3d">{t('discord_ui.relay_avatar_3d')}</option>
              </select>
            </div>
          </div>

          <DiscordResponsiveWorkspace
            editor={
              <div className="space-y-3">
                <DiscordTemplateBar
                  category="chat_relay"
                  serverId={server.id}
                  currentTemplate={mcToDiscord.template}
                  disabled={disabled}
                  onApply={(tpl) => updateMcToDiscord({ template: tpl })}
                />
                <DiscordMessageEditorFields
                  value={mcToDiscord.template}
                  placeholderContext="chat_relay"
                  disabled={disabled}
                  showWebhookPersona={mcToDiscord.mode === 'webhook_persona'}
                  showAllowMentions={false}
                  onChange={(template) => updateMcToDiscord({ template })}
                />
              </div>
            }
            previewProps={{
              context: 'chat_relay',
              mode: mcToDiscord.mode,
              avatarStyle: mcToDiscord.avatar_style,
              template: mcToDiscord.template,
              serverName: server.display_name || server.name,
              serverType: server.server_type,
              mcVersion: server.bedrock_version || server.mc_version,
              serverPort: server.port,
              serverIconUrl,
            }}
          />
        </div>
      ) : (
        <div className="space-y-4">
          <div>
            <div className="mb-1 flex items-center justify-between gap-2">
              <label className="flex min-w-0 items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
                <span className="truncate">{t('discord_ui.d2m_format_label')}</span>
                <Tooltip text={t('discord_ui.d2m_format_tip')} />
              </label>
              <DiscordPlaceholderInsertButton
                context="chat_relay"
                placeholders={DISCORD_TO_MC_PLACEHOLDER_DEFS}
                showCategoryTabs={false}
                fieldLabel={t('discord_ui.d2m_format_label')}
                disabled={disabled}
                onInsert={handleInsertDiscordToMc}
              />
            </div>
            <input
              ref={toMcInputRef}
              type="text"
              disabled={disabled}
              value={discordToMc.format_template}
              onChange={(e) => updateDiscordToMc({ format_template: e.target.value })}
              className={cn(INPUT_CLASS, 'tabular-nums text-sm')}
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-bold text-gray-700 dark:text-gray-100">
                {t('discord_ui.d2m_color_label')}
              </label>
              <div className="flex flex-wrap gap-1.5">
                {DISCORD_TO_MC_COLORS.map((c) => (
                  <button
                    key={c.value}
                    type="button"
                    disabled={disabled}
                    title={c.value}
                    onClick={() =>
                      updateDiscordToMc({ color: c.value as ServerDiscordToMcColor })
                    }
                    aria-pressed={discordToMc.color === c.value}
                    className={cn('inline-flex min-h-10 items-center gap-2 px-3 text-sm disabled:opacity-50', discordToMc.color === c.value ? 'btn-puffy' : 'btn-plain')}
                  >
                    <span
                      className="h-3.5 w-3.5 rounded-full border border-black/20"
                      style={{ backgroundColor: c.hex }}
                    />
                    <span>{c.value}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">
                <span>{t('discord_ui.d2m_bedrock_mode_label')}</span>
                <Tooltip text={t('discord_ui.d2m_bedrock_mode_tip')} />
              </label>
              <select
                value={discordToMc.bedrock_mode}
                disabled={disabled}
                onChange={(e) =>
                  updateDiscordToMc({ bedrock_mode: e.target.value as 'tellraw' | 'say' })
                }
                className={INPUT_CLASS}
              >
                <option value="say">{t('discord_ui.d2m_bedrock_say')}</option>
                <option value="tellraw">{t('discord_ui.d2m_bedrock_tellraw')}</option>
              </select>
            </div>
          </div>

          <div className="console-window break-words rounded-2xl px-4 py-3 text-sm [overflow-wrap:anywhere]">
            <span className="mr-2 text-sm font-bold text-gray-300">
              {t('discord_ui.d2m_preview_label')}
            </span>
            <span style={{ color: activeColorHex }}>{toMcPreview}</span>
          </div>
        </div>
      )}
    </AdvancedSection>
  )
}

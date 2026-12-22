'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server bidirectional Discord chat relay customization card with responsive workspace and explained variable pickers.
 * JA: レスポンシブ編集・プレビューと説明付き変数ピッカーを備えたサーバー単位の双方向 Discord チャット中継カード。
 */

import { useRef, useState } from 'react'
import { ArrowLeftRight } from 'lucide-react'

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordPlaceholderInsertButton from '@/components/discord/DiscordPlaceholderInsertButton'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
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
    <div className="card-puffy space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-base font-black text-gray-800 sm:text-lg dark:text-white">
            <ArrowLeftRight size={18} className="shrink-0 text-pastel-pink dark:text-dream-neon-pink" />
            <span>{t('discord_ui.chat_relay_title')}</span>
          </h3>
          <p className="text-xs text-gray-500 dark:text-gray-400">
            {t('discord_ui.chat_relay_desc')}
          </p>
        </div>
        <div className="flex rounded-2xl border border-pastel-blue/35 bg-pastel-blue/10 p-1 dark:border-dream-border dark:bg-dream-bg">
          {(['mc_to_discord', 'discord_to_mc'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setDirection(tab)}
              className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                direction === tab
                  ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white'
                  : 'text-gray-500 hover:text-gray-700 dark:text-gray-400'
              }`}
            >
              {t(`discord_ui.relay_tab_${tab}`)}
            </button>
          ))}
        </div>
      </div>

      {direction === 'mc_to_discord' ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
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
                className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-semibold text-gray-800 focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
              >
                <option value="plain">{t('discord_ui.relay_mode_plain')}</option>
                <option value="embed">{t('discord_ui.relay_mode_embed')}</option>
                <option value="webhook_persona">{t('discord_ui.relay_mode_webhook_persona')}</option>
              </select>
            </div>

            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
                <span>{t('discord_ui.relay_avatar_style_label')}</span>
                <Tooltip text={t('discord_ui.relay_avatar_style_tip')} />
              </label>
              <select
                value={mcToDiscord.avatar_style}
                disabled={disabled}
                onChange={(e) =>
                  updateMcToDiscord({ avatar_style: e.target.value as '2d' | '3d' })
                }
                className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-semibold text-gray-800 focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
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
              <label className="flex min-w-0 items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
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
              className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 font-mono text-xs text-gray-800 focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-gray-700 dark:text-gray-200">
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
                    className={`inline-flex items-center gap-1 rounded-xl border px-2 py-1 text-[10.5px] font-bold transition disabled:opacity-45 ${
                      discordToMc.color === c.value
                        ? 'border-pastel-blue bg-pastel-blue/30 text-gray-800 dark:border-dream-neon-blue dark:text-white'
                        : 'border-pastel-blue/25 bg-white/70 text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                    }`}
                  >
                    <span
                      className="h-2.5 w-2.5 rounded-full border border-black/20"
                      style={{ backgroundColor: c.hex }}
                    />
                    <span>{c.value}</span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1 flex items-center gap-1.5 text-xs font-bold text-gray-700 dark:text-gray-200">
                <span>{t('discord_ui.d2m_bedrock_mode_label')}</span>
                <Tooltip text={t('discord_ui.d2m_bedrock_mode_tip')} />
              </label>
              <select
                value={discordToMc.bedrock_mode}
                disabled={disabled}
                onChange={(e) =>
                  updateDiscordToMc({ bedrock_mode: e.target.value as 'tellraw' | 'say' })
                }
                className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-semibold text-gray-800 focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
              >
                <option value="say">{t('discord_ui.d2m_bedrock_say')}</option>
                <option value="tellraw">{t('discord_ui.d2m_bedrock_tellraw')}</option>
              </select>
            </div>
          </div>

          <div className="console-window break-words rounded-2xl px-3.5 py-2.5 text-xs [overflow-wrap:anywhere]">
            <span className="mr-2 text-[10px] font-bold uppercase text-gray-400">
              {t('discord_ui.d2m_preview_label')}
            </span>
            <span style={{ color: activeColorHex }}>{toMcPreview}</span>
          </div>
        </div>
      )}
    </div>
  )
}

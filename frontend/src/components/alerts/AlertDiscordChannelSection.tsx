'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert notification Discord Embed customization section using responsive editor/preview workspace.
 * JA: レスポンシブ編集・プレビュー基盤を用いたアラート通知向け Discord Embed カスタマイズセクション。
 */

import { useMemo } from 'react'
import { RotateCcw } from 'lucide-react'

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { createDefaultDiscordTemplate } from '@/lib/discordHelpers'
import type { DiscordMessageTemplatePayload } from '@/types'

interface Props {
  settings: Record<string, string>
  onChange: (next: Record<string, string>) => void
  disabled?: boolean
}

function parseAlertTemplate(raw: string | undefined): DiscordMessageTemplatePayload | null {
  const trimmed = String(raw ?? '').trim()
  if (!trimmed) return null
  try {
    const parsed = JSON.parse(trimmed)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null
    return createDefaultDiscordTemplate(parsed as Partial<DiscordMessageTemplatePayload>)
  } catch {
    return null
  }
}

export default function AlertDiscordChannelSection({
  settings,
  onChange,
  disabled = false,
}: Props) {
  const { t } = useI18n()

  const customTemplate = useMemo(
    () => parseAlertTemplate(settings.alert_discord_template_json),
    [settings.alert_discord_template_json],
  )
  const isCustom = customTemplate !== null
  const activeTemplate = customTemplate ?? createDefaultDiscordTemplate({ embed_enabled: true })

  const writeTemplate = (next: DiscordMessageTemplatePayload | null) => {
    onChange({
      ...settings,
      alert_discord_template_json: next ? JSON.stringify(next) : '',
    })
  }

  const handleToggleCustom = (checked: boolean) => {
    if (checked) {
      writeTemplate(
        createDefaultDiscordTemplate({
          embed_enabled: true,
          embed_title: '[{alert_severity}] {server_name}: {alert_rule_name}',
          embed_description: '{alert_metric}: **{alert_value}** (threshold: {alert_threshold})',
          embed_thumbnail_url: '{server_icon_url}',
          embed_footer: 'SectorTail Alerts',
          embed_timestamp: true,
        }),
      )
    } else {
      writeTemplate(null)
    }
  }

  return (
    <div className="mt-4 space-y-3 border-t border-pastel-blue/25 pt-4 dark:border-dream-border">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="flex items-center gap-2 text-xs font-black text-gray-700 dark:text-gray-200">
          <input
            type="checkbox"
            disabled={disabled}
            checked={isCustom}
            onChange={(e) => handleToggleCustom(e.target.checked)}
          />
          <span>{t('alerts.discord_template_custom_toggle')}</span>
          <Tooltip text={t('alerts.discord_template_custom_tip')} />
        </label>
        {isCustom && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => writeTemplate(null)}
            className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/35 px-2.5 py-1 text-[11px] font-bold text-gray-600 hover:bg-pastel-blue/15 disabled:opacity-45 dark:border-dream-border dark:text-gray-300"
          >
            <RotateCcw size={11} />
            <span>{t('alerts.discord_template_reset')}</span>
          </button>
        )}
      </div>

      {!isCustom ? (
        <p className="rounded-xl bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-600 dark:bg-dream-bg/50 dark:text-gray-300">
          {t('alerts.discord_template_default_hint')}
        </p>
      ) : (
        <DiscordResponsiveWorkspace
          editor={
            <div className="space-y-3">
              <DiscordTemplateBar
                category="alert"
                currentTemplate={activeTemplate}
                disabled={disabled}
                onApply={(tpl) => writeTemplate(tpl)}
              />
              <DiscordMessageEditorFields
                value={activeTemplate}
                placeholderContext="alert"
                disabled={disabled}
                showWebhookPersona={true}
                showAllowMentions={true}
                onChange={(tpl) => writeTemplate(tpl)}
              />
            </div>
          }
          previewProps={{
            context: 'alert',
            template: activeTemplate,
          }}
        />
      )}
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert notification Discord Embed customization section using responsive editor/preview workspace.
 * JA: レスポンシブ編集・プレビュー基盤を用いたアラート通知向け Discord Embed カスタマイズセクション。
 */

import { useMemo } from 'react'

import DiscordMessageEditorFields from '@/components/discord/DiscordMessageEditorFields'
import DiscordResponsiveWorkspace from '@/components/discord/DiscordResponsiveWorkspace'
import DiscordTemplateBar from '@/components/discord/DiscordTemplateBar'
import Switch from '@/components/ui/Switch'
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
    <div className="space-y-4">
      <Switch
        checked={isCustom}
        disabled={disabled}
        onChange={handleToggleCustom}
        label={t('alerts.discord_template_custom_toggle')}
        description={isCustom ? t('alerts.discord_template_custom_tip') : t('alerts.discord_template_default_hint')}
      />
      {isCustom && (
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

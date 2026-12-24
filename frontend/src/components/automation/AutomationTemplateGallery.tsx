'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Interactive template gallery shown when creating a new automation.
 * JA: オートメーション新規作成時に表示するインタラクティブテンプレートギャラリー。
 */

import { Bell, Clock, FilePlus2, Globe, HardDrive, MessageSquare, Play, Power, RotateCw, Save, Siren } from 'lucide-react'

import {
  AUTOMATION_TEMPLATES,
  type AutomationTemplateId,
} from '@/components/automation/automationTemplates'
import ChoiceCard from '@/components/ui/ChoiceCard'
import { useI18n } from '@/contexts/I18nContext'
import type { TriggerType } from '@/lib/automation'

interface Props {
  type: TriggerType
  /** EN: Offer templates for a whole server group. JA: サーバーグループ全体用のテンプレートを提示する。 */
  forGroup?: boolean
  onSelect: (templateId: AutomationTemplateId) => void
}

const TEMPLATE_ICONS = {
  nightly_backup: HardDrive,
  idle_auto_restart: RotateCw,
  countdown_restart: Clock,
  periodic_save: Save,
  discord_daily_report: Bell,
  player_join_discord_welcome: MessageSquare,
  crash_discord_alert: Siren,
  after_play_backup: HardDrive,
  empty_server_backup: HardDrive,
  monthly_world_reset: Globe,
  weekly_world_reset: Globe,
  group_daily_restart: RotateCw,
  group_idle_stop: Power,
  group_daily_start: Play,
  blank_custom: FilePlus2,
} as const

/**
 * EN: Render curated automation template cards allowing one-click setup for common server workflows.
 * JA: よくあるサーバー自動運用を 1 クリックで構築できるテンプレートカード群を描画する。
 */
export default function AutomationTemplateGallery({ type, forGroup = false, onSelect }: Props) {
  const { t } = useI18n()

  return (
    <div className="space-y-4">
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('automation.templates.gallery_subtitle')}</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {AUTOMATION_TEMPLATES.filter((template) => template.types.includes(type) && (template.id === 'blank_custom' || Boolean(template.forGroup) === forGroup)).map((template) => {
          const Icon = TEMPLATE_ICONS[template.id]
          return (
            <ChoiceCard
              key={template.id}
              onSelect={() => onSelect(template.id)}
              title={t(template.titleKey)}
              description={t(template.descKey)}
              icon={<Icon size={22} className="text-blue-600 dark:text-dream-neon-blue" />}
            />
          )
        })}
      </div>
    </div>
  )
}

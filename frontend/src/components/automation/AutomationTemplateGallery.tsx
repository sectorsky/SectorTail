'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Interactive template gallery shown when creating a new automation.
 * JA: オートメーション新規作成時に表示するインタラクティブテンプレートギャラリー。
 */

import { Bell, Clock, FilePlus2, Globe, HardDrive, MessageSquare, RotateCw, Save, Siren, Sparkles } from 'lucide-react'

import {
  AUTOMATION_TEMPLATES,
  type AutomationTemplateId,
} from '@/components/automation/automationTemplates'
import { useI18n } from '@/contexts/I18nContext'
import type { TriggerType } from '@/lib/automation'

interface Props {
  type: TriggerType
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
  blank_custom: FilePlus2,
} as const

/**
 * EN: Render curated automation template cards allowing one-click setup for common server workflows.
 * JA: よくあるサーバー自動運用を 1 クリックで構築できるテンプレートカード群を描画する。
 */
export default function AutomationTemplateGallery({ type, onSelect }: Props) {
  const { t } = useI18n()

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
        <Sparkles size={15} className="text-pastel-pink dark:text-dream-neon-pink" />
        <span>{t('automation.templates.gallery_subtitle')}</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {AUTOMATION_TEMPLATES.filter((tpl) => tpl.types.includes(type)).map((tpl) => {
          const Icon = TEMPLATE_ICONS[tpl.id]
          return (
            <button
              key={tpl.id}
              type="button"
              onClick={() => onSelect(tpl.id)}
              className="text-left p-4 rounded-2xl border-2 border-pastel-blue/35 dark:border-dream-border bg-white/80 dark:bg-dream-surface/70 hover:border-pastel-pink dark:hover:border-dream-neon-pink hover:shadow-puffy-pink/30 transition-all space-y-1.5"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-xl bg-pastel-blue/20 dark:bg-dream-bg flex items-center justify-center text-blue-600 dark:text-dream-neon-blue">
                    <Icon size={16} />
                  </div>
                  <span className="text-sm font-black text-gray-800 dark:text-white">
                    {t(tpl.titleKey)}
                  </span>
                </div>
                {tpl.hasConditionBadge && (
                  <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-pastel-purple/25 text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple">
                    {t('automation.templates.condition_attached_badge')}
                  </span>
                )}
              </div>
              <p className="text-xs text-gray-500 dark:text-gray-300 leading-relaxed pl-10">
                {t(tpl.descKey)}
              </p>
            </button>
          )
        })}
      </div>
    </div>
  )
}

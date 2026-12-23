'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One-click quick-fill preset chips for non-Discord automation tasks (command, notify, webhook, clone_server).
 * JA: 非 Discord 系オートメーションタスク（command / notify / webhook / clone_server）向け 1 クリックプリセットバー。
 */

import { Sparkles } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import type { AutomationTaskItem } from '@/lib/automation/taskTypes'

interface Props {
  task: AutomationTaskItem
  onParamChange: (key: string, value: any) => void
  onParamsReplace: (nextParams: Record<string, any>) => void
}

const WEBHOOK_JSON_STARTER = JSON.stringify(
  { event: 'scheduled_task', server: '{server_name}', message: 'Task executed.' },
  null,
  2,
)

export default function NonDiscordTaskPresetsBar({
  task,
  onParamChange,
  onParamsReplace,
}: Props) {
  const { t } = useI18n()
  const chipCls =
    'rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200'

  if (task.task_type === 'command') {
    const presets = [
      { id: 'save', labelKey: 'automation.non_discord_presets.cmd_save_flush', value: 'save-all flush' },
      { id: 'say', labelKey: 'automation.non_discord_presets.cmd_notice', value: 'say [Notice] Maintenance soon' },
      { id: 'wl', labelKey: 'automation.non_discord_presets.cmd_whitelist', value: 'whitelist reload' },
    ]
    return (
      <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1.5 flex items-center gap-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('automation.non_discord_presets.title')}</span>
        </p>
        <div className="flex flex-wrap gap-1.5">
          {presets.map((p) => (
            <button key={p.id} type="button" onClick={() => onParamChange('command', p.value)} className={chipCls}>
              {t(p.labelKey)}
            </button>
          ))}
        </div>
      </div>
    )
  }

  if (task.task_type === 'notify') {
    return (
      <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1.5 flex items-center gap-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('automation.non_discord_presets.title')}</span>
        </p>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() =>
              onParamsReplace({
                ...(task.params || {}),
                title: t('automation.non_discord_presets.notify_maint_title'),
                body: t('automation.non_discord_presets.notify_maint_body'),
                category: 'warning',
              })
            }
            className={chipCls}
          >
            {t('automation.non_discord_presets.notify_maint_btn')}
          </button>
          <button
            type="button"
            onClick={() =>
              onParamsReplace({
                ...(task.params || {}),
                title: t('automation.non_discord_presets.notify_backup_title'),
                body: t('automation.non_discord_presets.notify_backup_body'),
                category: 'success',
              })
            }
            className={chipCls}
          >
            {t('automation.non_discord_presets.notify_backup_btn')}
          </button>
        </div>
      </div>
    )
  }

  if (task.task_type === 'webhook') {
    return (
      <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1.5 flex items-center gap-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('automation.non_discord_presets.title')}</span>
        </p>
        <button
          type="button"
          onClick={() =>
            onParamsReplace({
              ...(task.params || {}),
              method: 'POST',
              content_type: 'application/json',
              body: WEBHOOK_JSON_STARTER,
            })
          }
          className={chipCls}
        >
          {t('automation.non_discord_presets.webhook_json_starter')}
        </button>
      </div>
    )
  }

  if (task.task_type === 'clone_server') {
    return (
      <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
        <p className="mb-1.5 flex items-center gap-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
          <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('automation.non_discord_presets.clone_tokens_label')}</span>
        </p>
        <div className="flex flex-wrap gap-1.5">
          {['{server_name}', '{date}'].map((tok) => (
            <button
              key={tok}
              type="button"
              onClick={() => {
                const cur = String(task.params?.name_template ?? '')
                onParamChange('name_template', cur ? `${cur} ${tok}` : tok)
              }}
              className={`${chipCls} font-mono`}
            >
              {tok}
            </button>
          ))}
        </div>
      </div>
    )
  }

  return null
}

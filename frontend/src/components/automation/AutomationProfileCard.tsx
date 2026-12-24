'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One automation written as "when, only if, do". Editing and switching on or off stay visible; the rest is in the menu.
 * JA: オートメーション 1 件を「いつ・条件・アクション」の形で示すカード。編集とオン・オフだけを表に出し、ほかはメニューに置く。
 */
import type { ReactNode } from 'react'
import { CalendarClock, Copy, Download, FlaskConical, History, Play, Settings, Trash2, Zap } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { StatusDot } from '@/components/ui/StatusPill'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { describeConditions, describeTrigger, type Automation } from '@/lib/automation'
import { buildAutomationLastRunLabel, summarizeAutomationTask } from '@/lib/automationUi'
import { cn, formatDate, langToBcp47 } from '@/lib/utils'

interface AutomationProfileCardProps {
  profile: Automation
  /** EN: Given on the global page to name target servers. JA: 全体の画面で、対象サーバーの名前を示すために渡す。 */
  servers?: Array<{ id?: string; name?: string; display_name?: string }>
  testHref: string
  isRunning: boolean
  canExecute: boolean
  canWrite: boolean
  onRunNow: () => void
  onHistory: () => void
  onDuplicate: () => void
  onExport: () => void
  onToggle: () => void
  onEdit: () => void
  onDelete: () => void
}

function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex gap-3">
      <dt className="w-20 shrink-0 text-sm font-bold text-gray-600 dark:text-gray-300">{label}</dt>
      <dd className="min-w-0 flex-1 text-sm font-semibold text-gray-800 [overflow-wrap:anywhere] dark:text-gray-100">{children}</dd>
    </div>
  )
}

export default function AutomationProfileCard({ profile, servers, testHref, isRunning, canExecute, canWrite, onRunNow, onHistory, onDuplicate, onExport, onToggle, onEdit, onDelete }: AutomationProfileCardProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const { trigger, conditions, tasks } = profile
  const Icon = trigger.type === 'event' ? Zap : CalendarClock
  const stateLabel = t(profile.is_enabled ? 'automation.enabled' : 'automation.disabled')
  const footnotes = [
    buildAutomationLastRunLabel(t, profile.last_run, (value) => formatDate(value, timezone, langToBcp47(lang))),
    ...(profile.notification_center_mode === 'always' ? [] : [t('automation.card.notify_mode', { mode: t(`automation.notify_mode.${profile.notification_center_mode}`) })]),
  ]

  return (
    <article aria-label={profile.name} className={cn('card-puffy flex flex-col gap-4 p-5', !profile.is_enabled && 'opacity-75')}>
      <header className="flex items-start gap-3">
        <span
          title={t(`automation.type.${trigger.type}`)}
          className={cn('flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl', trigger.type === 'event' ? 'bg-pastel-pink/50 text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink' : 'bg-pastel-blue/50 text-blue-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue')}
        >
          <Icon size={21} aria-hidden="true" />
          <span className="sr-only">{t(`automation.type.${trigger.type}`)}</span>
        </span>
        <h3 className="min-w-0 flex-1 self-center break-words text-lg font-black leading-snug text-gray-800 dark:text-white">{profile.name}</h3>
        {canWrite ? (
          <div className="shrink-0 self-center">
            <Switch checked={profile.is_enabled} onChange={onToggle} label={<span className="sr-only">{`${profile.name}: ${stateLabel}`}</span>} />
          </div>
        ) : (
          <span className="flex shrink-0 items-center gap-2 self-center text-sm font-bold text-gray-700 dark:text-gray-200"><StatusDot status={profile.is_enabled ? 'running' : 'stopped'} /> {stateLabel}</span>
        )}
      </header>

      <dl className="flex-1 space-y-2 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
        <Line label={t('automation.tab_trigger')}>{describeTrigger(t, trigger, { globalTimezone: timezone, servers })}</Line>
        {conditions.children.length > 0 && <Line label={t('automation.tab_conditions')}>{describeConditions(t, conditions, undefined, servers)}</Line>}
        <Line label={t('automation.tab_tasks')}>
          {tasks.length === 0 ? t('automation.no_tasks') : (
            <ol className="space-y-1">
              {tasks.map((task, index) => {
                const { typeLabel, detail } = summarizeAutomationTask(t, task)
                return (
                  <li key={index}>
                    {tasks.length > 1 && <span className="mr-1.5 tabular-nums text-gray-600 dark:text-gray-300">{index + 1}.</span>}
                    {typeLabel}
                    {detail && <span className="font-normal text-gray-600 dark:text-gray-300"> ({detail})</span>}
                  </li>
                )
              })}
            </ol>
          )}
        </Line>
      </dl>

      <footer className="flex flex-wrap items-center gap-2.5">
        <p className="min-w-0 flex-1 basis-full text-sm sm:basis-40 text-gray-600 dark:text-gray-300">{isRunning ? t('automation.run_now_running') : footnotes.join(t('ui.list_separator'))}</p>
        {canWrite && (
          <button type="button" onClick={onEdit} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
            <Settings size={17} aria-hidden="true" /> {t('automation.card.edit_btn')}
          </button>
        )}
        <ActionMenu
          items={[
            { key: 'run', label: t('automation.card.run_now_btn'), icon: Play, onSelect: onRunNow, disabled: isRunning, hidden: !canExecute },
            { key: 'test', label: t('automation.card.test_btn'), icon: FlaskConical, href: testHref },
            { key: 'history', label: t('automation.card.history_btn'), icon: History, onSelect: onHistory },
            { key: 'duplicate', label: t('automation.card.duplicate_btn'), icon: Copy, onSelect: onDuplicate, hidden: !canWrite },
            { key: 'export', label: t('automation.card.export_btn'), icon: Download, onSelect: onExport },
            { key: 'delete', label: t('automation.card.delete_btn'), icon: Trash2, danger: true, onSelect: onDelete, hidden: !canWrite },
          ]}
        />
      </footer>
    </article>
  )
}

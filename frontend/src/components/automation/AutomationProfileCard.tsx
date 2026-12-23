'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation card showing its trigger type, state, notification mode, and trigger, conditions, and actions summary.
 * JA: 種別・有効状態・通知モードとトリガー・条件・アクションの要約を表示するオートメーションカード。
 */

import Link from 'next/link'
import { motion } from 'framer-motion'
import {
  CalendarClock,
  Clock,
  Copy,
  Download,
  FlaskConical,
  History,
  Settings,
  ToggleLeft,
  ToggleRight,
  Trash2,
  Zap,
} from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { NOTIFICATION_MODE_ICONS } from '@/components/automation/NotificationModePicker'
import { describeConditions, describeTrigger, type Automation } from '@/lib/automation'
import { buildAutomationLastRunLabel, summarizeAutomationTask } from '@/lib/automationUi'
import { formatDate, langToBcp47 } from '@/lib/utils'

const PRIMARY_BTN =
  'inline-flex items-center justify-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-bold shadow-xs transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0'

const SECONDARY_BTN =
  'inline-flex items-center gap-1 rounded-xl border border-pastel-blue/30 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 transition hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg/70 dark:text-gray-200 dark:hover:bg-dream-surface'

interface AutomationProfileCardProps {
  profile: Automation
  /** EN: Given on the global page to name target servers. / JA: 全体画面で対象サーバー名を示すために渡す。 */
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

function SummaryRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-2">
      <dt className="w-18 shrink-0 font-black text-gray-500 dark:text-gray-400">{label}</dt>
      <dd className="min-w-0 flex-1 break-words [overflow-wrap:anywhere]">{children}</dd>
    </div>
  )
}

export default function AutomationProfileCard({
  profile,
  servers,
  testHref,
  isRunning,
  canExecute,
  canWrite,
  onRunNow,
  onHistory,
  onDuplicate,
  onExport,
  onToggle,
  onEdit,
  onDelete,
}: AutomationProfileCardProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)

  const { trigger, conditions, tasks } = profile
  const previewTasks = tasks.slice(0, 3)
  const remainingTasks = tasks.length - previewTasks.length
  const hasConditions = conditions.children.length > 0
  const TypeIcon = trigger.type === 'event' ? Zap : CalendarClock
  const ModeIcon = NOTIFICATION_MODE_ICONS[profile.notification_center_mode]
  const modeLabel = t('automation.card.notify_mode', { mode: t(`automation.notify_mode.${profile.notification_center_mode}`) })

  return (
    <div className={`card-puffy flex flex-col justify-between gap-3 p-4 sm:p-5 ${!profile.is_enabled ? 'opacity-75' : ''}`}>
      {/* Tier 1: Full-width title + enabled state switch */}
      <div className="flex items-start justify-between gap-2.5 sm:gap-3">
        <h3
          className="line-clamp-2 min-w-0 flex-1 break-words text-base font-black leading-snug text-gray-800 dark:text-white"
          title={profile.name}
        >
          {profile.name}
        </h3>
        <div className="flex shrink-0 items-center gap-1.5">
          {canWrite ? (
            <button
              type="button"
              onClick={onToggle}
              title={t(profile.is_enabled ? 'automation.disable_title' : 'automation.enable_title')}
              aria-label={t(profile.is_enabled ? 'automation.disable_title' : 'automation.enable_title')}
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-black transition hover:opacity-90 ${
                profile.is_enabled
                  ? 'border-emerald-300/70 bg-emerald-50 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-500/20 dark:text-emerald-200'
                  : 'border-slate-300/70 bg-slate-100 text-slate-600 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
              }`}
            >
              {profile.is_enabled ? <ToggleRight size={16} /> : <ToggleLeft size={16} />}
              <span>{t(profile.is_enabled ? 'automation.enabled' : 'automation.disabled')}</span>
            </button>
          ) : (
            <span
              className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-black ${
                profile.is_enabled
                  ? 'border-emerald-300/70 bg-emerald-50 text-emerald-700 dark:border-emerald-500/40 dark:bg-emerald-500/20 dark:text-emerald-200'
                  : 'border-slate-300/70 bg-slate-100 text-slate-600 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
              }`}
            >
              {t(profile.is_enabled ? 'automation.enabled' : 'automation.disabled')}
            </span>
          )}
          <Tooltip
            text={t(profile.is_enabled ? 'automation.card.toggle_disable_tip' : 'automation.card.toggle_enable_tip')}
            ariaLabel={t(profile.is_enabled ? 'automation.disable_title' : 'automation.enable_title')}
          />
        </div>
      </div>

      {/* Tier 2: Trigger type, trigger / conditions / actions summary, and last run timestamp */}
      <div className="space-y-2 text-xs text-gray-500 dark:text-gray-400">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded-xl px-2.5 py-0.5 text-[11px] font-black text-gray-700 ${
              trigger.type === 'event'
                ? 'bg-pastel-pink/45 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                : 'bg-pastel-blue/40 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue'
            }`}
          >
            <TypeIcon size={12} /> {t(`automation.type.${trigger.type}`)}
          </span>
          <span className="inline-flex items-center gap-1 rounded-xl bg-pastel-yellow/35 px-2.5 py-0.5 text-[11px] font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-300" title={modeLabel}>
            <ModeIcon size={12} /> {t(`automation.notify_mode.${profile.notification_center_mode}`)}
          </span>
        </div>

        <dl className="space-y-1.5 rounded-2xl bg-pastel-blue/15 px-3 py-2 text-[11.5px] text-gray-700 dark:bg-dream-bg/80 dark:text-gray-200">
          <SummaryRow label={t('automation.tab_trigger')}>
            {describeTrigger(t, trigger, { globalTimezone: timezone, servers })}
          </SummaryRow>
          {hasConditions && <SummaryRow label={t('automation.tab_conditions')}>{describeConditions(t, conditions, undefined, servers)}</SummaryRow>}
          <SummaryRow label={t('automation.tab_tasks')}>
            {tasks.length === 0 ? '-' : (
              <span className="flex flex-wrap items-center gap-1">
                {previewTasks.map((task, idx) => {
                  const info = summarizeAutomationTask(t, task)
                  return (
                    <span
                      key={idx}
                      className="max-w-full truncate rounded-lg border border-pastel-blue/30 bg-white/75 px-2 py-0.5 text-[10.5px] font-bold dark:border-dream-border dark:bg-dream-surface/80"
                      title={info.detail ? `${info.typeLabel} — ${info.detail}` : info.typeLabel}
                    >
                      {idx + 1}. {info.typeLabel}
                    </span>
                  )
                })}
                {remainingTasks > 0 && (
                  <span className="text-[10.5px] font-bold">{t('automation.card.more_tasks', { count: remainingTasks })}</span>
                )}
              </span>
            )}
          </SummaryRow>
        </dl>

        <p className="flex items-center gap-1.5 text-[11px] text-gray-500 dark:text-gray-400">
          <Clock size={12} className="shrink-0" />
          <span className="min-w-0 break-words">
            {buildAutomationLastRunLabel(t, profile.last_run, (v) => formatDate(v, timezone, locale))}
          </span>
        </p>
      </div>

      {/* Tier 3: Labeled primary action bar and explanatory secondary controls */}
      <div className="space-y-2 border-t border-pastel-blue/20 pt-3 dark:border-dream-border">
        <div className="flex flex-wrap items-center gap-1.5">
          {canExecute && (
            <button
              type="button"
              onClick={onRunNow}
              disabled={isRunning}
              title={t('automation.card.run_now_tip')}
              className={`${PRIMARY_BTN} border-amber-300/60 bg-amber-50 text-amber-700 hover:bg-amber-100 dark:border-amber-500/40 dark:bg-amber-500/15 dark:text-amber-200 dark:hover:bg-amber-500/25`}
            >
              {isRunning ? (
                <motion.span
                  animate={{ rotate: 360 }}
                  transition={{ repeat: Infinity, duration: 1.2, ease: 'linear' }}
                  className="inline-flex"
                >
                  <Zap size={13} />
                </motion.span>
              ) : (
                <Zap size={13} />
              )}
              <span>{t('automation.card.run_now_btn')}</span>
            </button>
          )}
          <Link
            href={testHref}
            title={t('automation.card.test_tip')}
            className={`${PRIMARY_BTN} border-violet-300/60 bg-violet-50 text-violet-700 hover:bg-violet-100 dark:border-dream-neon-purple/40 dark:bg-dream-neon-purple/15 dark:text-violet-200 dark:hover:bg-dream-neon-purple/25`}
          >
            <FlaskConical size={13} />
            <span>{t('automation.card.test_btn')}</span>
          </Link>
          {canWrite && (
            <button
              type="button"
              onClick={onEdit}
              title={t('automation.card.edit_tip')}
              className={`${PRIMARY_BTN} border-pastel-blue/60 bg-pastel-blue/25 text-gray-800 hover:bg-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white dark:hover:bg-dream-border/60`}
            >
              <Settings size={13} />
              <span>{t('automation.card.edit_btn')}</span>
            </button>
          )}
          <span className="ml-auto shrink-0">
            <Tooltip text={t('automation.card.actions_tip')} ariaLabel={t('automation.card.run_now_btn')} />
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button type="button" onClick={onHistory} title={t('automation.card.history_tip')} className={SECONDARY_BTN}>
            <History size={12} />
            <span>{t('automation.card.history_btn')}</span>
          </button>
          <button type="button" onClick={onExport} title={t('automation.card.export_tip')} className={SECONDARY_BTN}>
            <Download size={12} />
            <span>{t('automation.card.export_btn')}</span>
          </button>
          {canWrite && (
            <>
              <button type="button" onClick={onDuplicate} title={t('automation.card.duplicate_tip')} className={SECONDARY_BTN}>
                <Copy size={12} />
                <span>{t('automation.card.duplicate_btn')}</span>
              </button>
              <button
                type="button"
                onClick={onDelete}
                title={t('automation.card.delete_tip')}
                className="ml-auto inline-flex items-center gap-1 rounded-xl border border-rose-200/70 bg-rose-50/80 px-2.5 py-1 text-[11px] font-bold text-rose-600 transition hover:bg-rose-100 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-300 dark:hover:bg-rose-500/20"
              >
                <Trash2 size={12} />
                <span>{t('automation.card.delete_btn')}</span>
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

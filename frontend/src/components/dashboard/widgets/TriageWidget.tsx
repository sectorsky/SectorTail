'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Answers "do I need to do anything?" It is one calm line when nothing is wrong, and otherwise lists each matter
 *     with the action that settles it.
 * JA: 「何かする必要があるか」に答えるウィジェット。問題がなければ 1 行で伝え、あれば 1 件ずつ、解決するための操作と
 *     一緒に並べる。
 */
import type { ReactNode } from 'react'
import Link from 'next/link'
import { AlertTriangle, ArrowUpCircle, BellRing, Check, CheckCircle2, CircleAlert, Clock, ServerCrash, X } from 'lucide-react'
import { resolveNotificationText } from '@/components/notifications/notificationHelpers'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'
import type { DashboardTriageData } from '@/types'

interface TriageWidgetProps {
  data?: DashboardTriageData
  busyConfirmIds: Record<string, boolean>
  busyNotifIds?: Record<string, boolean>
  onDecideConfirmation: (confirmationId: string, decision: 'approve' | 'reject') => void
  onAcknowledgeNotification?: (notificationId: string) => void
}

const TONES = {
  danger: { row: 'bg-red-50 dark:bg-red-950/30', icon: 'text-red-600 dark:text-red-300' },
  caution: { row: 'bg-amber-50 dark:bg-amber-900/20', icon: 'text-amber-700 dark:text-amber-200' },
  info: { row: 'bg-pastel-blue/20 dark:bg-dream-bg/60', icon: 'text-blue-600 dark:text-dream-neon-blue' },
} as const
const BUTTON = 'btn-plain inline-flex min-h-10 items-center gap-1.5 px-3.5 text-sm disabled:opacity-50'

interface MatterProps {
  tone: keyof typeof TONES
  icon: typeof AlertTriangle
  title: string
  detail?: string
  children: ReactNode
}

function Matter({ tone, icon: Icon, title, detail, children }: MatterProps) {
  return (
    <li className={cn('flex flex-wrap items-center gap-3 rounded-3xl p-4', TONES[tone].row)}>
      <Icon size={21} aria-hidden="true" className={cn('shrink-0', TONES[tone].icon)} />
      <div className="min-w-0 flex-1 basis-52">
        <p className="break-words text-base font-extrabold text-gray-800 dark:text-white">{title}</p>
        {detail && <p className="break-words text-sm text-gray-600 dark:text-gray-300">{detail}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </li>
  )
}

export default function TriageWidget({ data, busyConfirmIds, busyNotifIds = {}, onDecideConfirmation, onAcknowledgeNotification }: TriageWidgetProps) {
  const { t } = useI18n()
  const count = data?.issue_count ?? 0

  if (count === 0) {
    return (
      <section aria-label={t('dashboard.widget_triage')} className="flex items-center gap-3 rounded-3xl border-2 border-pastel-green bg-gradient-to-r from-pastel-green/45 to-pastel-green/15 px-5 py-4 dark:border-dream-neon-green/40 dark:from-dream-neon-green/15 dark:to-dream-neon-green/5">
        <CheckCircle2 size={24} aria-hidden="true" className="shrink-0 text-emerald-700 dark:text-dream-neon-green" />
        <p className="text-base font-extrabold text-gray-800 dark:text-white">{t('dashboard.triage_all_healthy')}</p>
      </section>
    )
  }

  const update = data?.system_update
  const open = (href: string) => <Link href={href} className={BUTTON}>{t('dashboard.triage_open_link')}</Link>
  const scope = (name: string) => name || t('dashboard.triage_global_scope')

  return (
    <SectionCard title={t('dashboard.widget_triage')} icon={CircleAlert} description={t('dashboard.triage_issue_count', { count })}>
      <ul className="space-y-2.5">
        {(data?.problem_servers ?? []).map((server) => (
          <Matter
            key={server.id}
            tone="danger"
            icon={ServerCrash}
            title={server.display_name || server.name}
            detail={t(server.ghost ? 'dashboard.triage_server_lost' : server.crash_guard_open ? 'dashboard.triage_server_guarded' : 'dashboard.triage_server_crashed')}
          >
            {open(`/servers/${server.id}`)}
          </Matter>
        ))}

        {(data?.open_alerts ?? []).map((incident) => (
          <Matter
            key={incident.id}
            tone="danger"
            icon={AlertTriangle}
            title={incident.rule_name || incident.metric}
            detail={[
              scope(incident.server_name),
              t(`alerts.severity_${incident.severity}`),
              incident.has_proposal ? t('dashboard.triage_proposal_badge') : '',
            ].filter(Boolean).join(t('ui.list_separator'))}
          >
            {open(`/alerts/incidents/${incident.id}`)}
          </Matter>
        ))}

        {(data?.pending_confirmations ?? []).map((item) => (
          <Matter key={item.id} tone="caution" icon={Clock} title={item.profile_name} detail={`${t('dashboard.triage_confirm_label')}${t('ui.list_separator')}${scope(item.server_name)}`}>
            {item.can_decide && (
              <>
                <button type="button" disabled={Boolean(busyConfirmIds[item.id])} onClick={() => onDecideConfirmation(item.id, 'approve')} className={BUTTON}>
                  <Check size={16} aria-hidden="true" /> {t('dashboard.triage_approve')}
                </button>
                <button type="button" disabled={Boolean(busyConfirmIds[item.id])} onClick={() => onDecideConfirmation(item.id, 'reject')} className={BUTTON}>
                  <X size={16} aria-hidden="true" /> {t('dashboard.triage_reject')}
                </button>
              </>
            )}
            {open(item.server_id ? `/servers/${item.server_id}/automation` : '/admin/automation')}
          </Matter>
        ))}

        {(data?.failed_notifications ?? []).map((notification) => (
          <Matter
            key={notification.id}
            tone="caution"
            icon={BellRing}
            title={resolveNotificationText(notification.title, t)}
            detail={notification.message ? resolveNotificationText(notification.message, t) : undefined}
          >
            {onAcknowledgeNotification && (
              <button type="button" disabled={Boolean(busyNotifIds[notification.id])} onClick={() => onAcknowledgeNotification(notification.id)} className={BUTTON}>
                <Check size={16} aria-hidden="true" /> {t('dashboard.triage_acknowledge')}
              </button>
            )}
            {open('/notifications')}
          </Matter>
        ))}

        {update?.has_update && (
          <Matter tone="info" icon={ArrowUpCircle} title={t('dashboard.triage_update_available', { version: update.latest_version })}>
            {open('/admin/update')}
          </Matter>
        )}
      </ul>
    </SectionCard>
  )
}

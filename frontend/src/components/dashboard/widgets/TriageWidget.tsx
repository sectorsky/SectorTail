'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Status and attention widget surfacing open alerts, pending confirmations, failed servers/tasks, and updates.
 * JA: 未解決アラート・承認待ちスケジュール・異常サーバー・失敗通知・更新通知を最上段へ集約するステータス＆要確認ウィジェット。
 */

import Link from 'next/link'
import { AlertOctagon, AlertTriangle, ArrowUpCircle, Check, CheckCircle2, Clock, ServerCrash, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { resolveNotificationText } from '@/components/notifications/notificationHelpers'
import { DashboardTriageData } from '@/types'

interface TriageWidgetProps {
  data?: DashboardTriageData
  busyConfirmIds: Record<string, boolean>
  busyNotifIds?: Record<string, boolean>
  onDecideConfirmation: (confirmationId: string, decision: 'approve' | 'reject') => void
  onAcknowledgeNotification?: (notificationId: string) => void
}

/**
 * EN: Render either a compact healthy status bar when issue_count is zero or categorized actionable items.
 * JA: 要対応件数が 0 のときはコンパクトな正常バーを、1 件以上のときは種別ごとの対処項目一覧を描画する。
 */
export default function TriageWidget({
  data,
  busyConfirmIds,
  busyNotifIds = {},
  onDecideConfirmation,
  onAcknowledgeNotification,
}: TriageWidgetProps) {
  const { t } = useI18n()
  const issueCount = data?.issue_count ?? 0

  if (issueCount === 0) {
    return (
      <div className="card-puffy px-5 py-4 border-pastel-green/60 dark:border-dream-neon-green/35 bg-pastel-green/15 dark:bg-dream-surface space-y-2.5">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={18} className="text-emerald-600 dark:text-dream-neon-green shrink-0" />
            <h2 className="font-black text-base text-gray-800 dark:text-white">
              {t('dashboard.widget_triage')}
            </h2>
          </div>
          <span className="px-3 py-1 rounded-full text-xs font-black bg-green-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-dream-neon-green">
            {t('dashboard.triage_status_ok')}
          </span>
        </div>
        <p className="text-sm font-bold text-gray-700 dark:text-gray-200">
          {t('dashboard.triage_all_healthy')}
        </p>
      </div>
    )
  }

  const alerts = data?.open_alerts ?? []
  const confirmations = data?.pending_confirmations ?? []
  const problemServers = data?.problem_servers ?? []
  const failedNotifs = data?.failed_notifications ?? []
  const sysUpdate = data?.system_update

  return (
    <div className="card-puffy p-5 border-pastel-pink/60 dark:border-dream-neon-pink/40 space-y-3">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <AlertOctagon size={18} className="text-pink-500 dark:text-dream-neon-pink" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_triage')}
          </h2>
        </div>
        <span className="px-3 py-1 rounded-full text-xs font-black bg-pastel-pink/40 dark:bg-pink-900/40 text-pink-800 dark:text-dream-neon-pink">
          {t('dashboard.triage_issue_count', { count: issueCount })}
        </span>
      </div>

      <div className="space-y-2">
        {sysUpdate && sysUpdate.has_update && (
          <div className="flex items-center justify-between gap-3 flex-wrap p-3 rounded-2xl bg-pastel-blue/20 dark:bg-dream-bg/70 border border-pastel-blue/40 dark:border-dream-border">
            <div className="flex items-center gap-2.5 min-w-0">
              <ArrowUpCircle size={16} className="text-blue-500 dark:text-dream-neon-blue shrink-0" />
              <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                {t('dashboard.triage_update_available', { version: sysUpdate.latest_version })}
              </span>
            </div>
            <Link
              href="/admin/update"
              className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-blue-600 dark:text-dream-neon-blue hover:bg-pastel-blue/15 shadow-xs"
            >
              {t('dashboard.triage_open_link')}
            </Link>
          </div>
        )}

        {confirmations.map((conf) => {
          const busy = Boolean(busyConfirmIds[conf.id])
          const schedHref = conf.server_id ? `/servers/${conf.server_id}/automation` : '/admin/automation'
          return (
            <div
              key={conf.id}
              className="flex items-center justify-between gap-3 flex-wrap p-3 rounded-2xl bg-pastel-yellow/35 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-700/50"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <Clock size={16} className="text-amber-600 dark:text-dream-neon-yellow shrink-0" />
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-[11px] font-black px-2 py-0.5 rounded-full bg-amber-100 dark:bg-amber-900/50 text-amber-800 dark:text-dream-neon-yellow">
                      {t('dashboard.triage_confirm_label')}
                    </span>
                    <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                      {conf.profile_name}
                    </span>
                  </div>
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                    {conf.server_name || t('dashboard.triage_global_scope')}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                {conf.can_decide && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onDecideConfirmation(conf.id, 'approve')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-green/70 dark:bg-emerald-900/50 text-emerald-800 dark:text-dream-neon-green text-xs font-bold shadow-xs hover:opacity-90 disabled:opacity-40"
                    >
                      <Check size={12} /> {t('dashboard.triage_approve')}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onDecideConfirmation(conf.id, 'reject')}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-pink/60 dark:bg-pink-900/40 text-pink-800 dark:text-dream-neon-pink text-xs font-bold shadow-xs hover:opacity-90 disabled:opacity-40"
                    >
                      <X size={12} /> {t('dashboard.triage_reject')}
                    </button>
                  </>
                )}
                <Link
                  href={schedHref}
                  className="px-2.5 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/40 dark:border-dream-border text-xs font-bold text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/15 shadow-xs"
                >
                  {t('dashboard.triage_open_link')}
                </Link>
              </div>
            </div>
          )
        })}

        {alerts.map((inc) => (
          <div
            key={inc.id}
            className="flex items-center justify-between gap-3 flex-wrap p-3 rounded-2xl bg-red-50/70 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <AlertTriangle size={16} className="text-red-500 dark:text-red-400 shrink-0" />
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-[11px] font-black px-2 py-0.5 rounded-full bg-red-100 dark:bg-red-900/50 text-red-700 dark:text-red-300">
                    {t('dashboard.triage_alert_label')} · {inc.severity}
                  </span>
                  <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                    {inc.rule_name || inc.metric}
                  </span>
                  {inc.has_proposal && (
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-pastel-purple/40 dark:bg-purple-900/40 text-purple-800 dark:text-dream-neon-purple">
                      {t('dashboard.triage_proposal_badge')}
                    </span>
                  )}
                </div>
                <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                  {inc.server_name || t('dashboard.triage_global_scope')} · {inc.metric}
                </p>
              </div>
            </div>
            <Link
              href={`/alerts/incidents/${inc.id}`}
              className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-red-200 dark:border-red-900/50 text-xs font-bold text-red-600 dark:text-red-300 hover:bg-red-50 dark:hover:bg-red-900/30 shadow-xs"
            >
              {t('dashboard.triage_open_link')}
            </Link>
          </div>
        ))}

        {problemServers.map((srv) => (
          <div
            key={srv.id}
            className="flex items-center justify-between gap-3 flex-wrap p-3 rounded-2xl bg-orange-50/70 dark:bg-orange-950/30 border border-orange-200 dark:border-orange-900/50"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <ServerCrash size={16} className="text-orange-500 dark:text-orange-300 shrink-0" />
              <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                {srv.display_name || srv.name}
              </span>
              <span className="text-[11px] font-black px-2 py-0.5 rounded-full bg-orange-100 dark:bg-orange-900/50 text-orange-700 dark:text-orange-300">
                {srv.ghost
                  ? t('dashboard.triage_server_lost')
                  : srv.crash_guard_open
                    ? t('dashboard.triage_server_guarded')
                    : t('dashboard.triage_server_crashed')}
              </span>
            </div>
            <Link
              href={`/servers/${srv.id}`}
              className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-orange-200 dark:border-orange-900/50 text-xs font-bold text-orange-700 dark:text-orange-300 hover:bg-orange-50 dark:hover:bg-orange-900/30 shadow-xs"
            >
              {t('dashboard.triage_open_link')}
            </Link>
          </div>
        ))}

        {failedNotifs.map((notif) => {
          const busyNotif = Boolean(busyNotifIds[notif.id])
          return (
            <div
              key={notif.id}
              className="flex items-center justify-between gap-3 flex-wrap p-3 rounded-2xl bg-pastel-pink/20 dark:bg-dream-bg/60 border border-pastel-pink/40 dark:border-dream-border"
            >
              <div className="min-w-0 flex-1">
                <span className="text-[11px] font-black px-2 py-0.5 rounded-full bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 mr-2">
                  {t('dashboard.triage_failed_notif')}
                </span>
                <span className="text-sm font-bold text-gray-800 dark:text-white">
                  {resolveNotificationText(notif.title, t)}
                </span>
                {notif.message && (
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mt-0.5 truncate">
                    {resolveNotificationText(notif.message, t)}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                {onAcknowledgeNotification && (
                  <button
                    type="button"
                    disabled={busyNotif}
                    onClick={() => onAcknowledgeNotification(notif.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-green/60 dark:bg-emerald-900/45 text-emerald-800 dark:text-dream-neon-green text-xs font-bold shadow-xs hover:opacity-90 disabled:opacity-40"
                  >
                    <Check size={12} /> {t('dashboard.triage_acknowledge')}
                  </button>
                )}
                <Link
                  href="/notifications"
                  className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-pink/40 dark:border-dream-border text-xs font-bold text-gray-700 dark:text-gray-200 hover:bg-pastel-pink/15 shadow-xs"
                >
                  {t('dashboard.triage_open_link')}
                </Link>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

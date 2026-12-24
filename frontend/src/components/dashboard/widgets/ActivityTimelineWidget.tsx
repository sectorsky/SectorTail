'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Activity timeline widget presenting recent notifications and permission-gated audit events.
 * JA: 直近のシステム通知および権限に応じた監査ログ履歴を時系列で表示するタイムラインウィジェット。
 */

import { useState } from 'react'
import Link from 'next/link'
import { Activity, ExternalLink } from 'lucide-react'
import { AuditActionIcon } from '@/components/icons/semanticIcons'
import { NotificationTypeIcon } from '@/components/notifications/NotificationMetaBadges'
import { parseNotificationDetail, resolveNotificationText } from '@/components/notifications/notificationHelpers'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { langToBcp47 } from '@/lib/utils'
import { DashboardActivityTimelineData } from '@/types'

interface ActivityTimelineWidgetProps {
  data?: DashboardActivityTimelineData
}

/**
 * EN: Render chronological tabs for recent notifications and administrative audit logs.
 * JA: 最近の通知タブおよび管理者向け監査ログタブを切り替えて時系列一覧を表示する。
 */
export default function ActivityTimelineWidget({ data }: ActivityTimelineWidgetProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const canViewAudit = Boolean(data?.can_view_audit)
  const [tab, setTab] = useState<'notifications' | 'audit'>('notifications')

  const effectiveTab = tab === 'audit' && !canViewAudit ? 'notifications' : tab
  const notifications = data?.notifications ?? []
  const auditLogs = data?.audit_logs ?? []

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <Activity size={18} className="text-pink-500 dark:text-dream-neon-pink" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_activity_timeline')}
          </h2>
        </div>

        <div className="flex items-center gap-2">
          {canViewAudit && (
            <div className="inline-flex rounded-xl p-1 bg-pastel-pink/15 dark:bg-dream-bg/80 border border-pastel-pink/30 dark:border-dream-border">
              <button
                type="button"
                onClick={() => setTab('notifications')}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors ${
                  effectiveTab === 'notifications'
                    ? 'bg-white dark:bg-dream-surface text-gray-800 dark:text-white shadow-xs'
                    : 'text-gray-500 dark:text-gray-400'
                }`}
              >
                {t('dashboard.tab_notifications')}
              </button>
              <button
                type="button"
                onClick={() => setTab('audit')}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors ${
                  effectiveTab === 'audit'
                    ? 'bg-white dark:bg-dream-surface text-gray-800 dark:text-white shadow-xs'
                    : 'text-gray-500 dark:text-gray-400'
                }`}
              >
                {t('dashboard.tab_audit')}
              </button>
            </div>
          )}
          <Link
            href={effectiveTab === 'audit' ? '/admin/audit' : '/notifications'}
            className="inline-flex items-center gap-1 text-xs font-bold text-pink-600 dark:text-dream-neon-pink hover:underline"
          >
            <span>{t('dashboard.open_all')}</span>
            <ExternalLink size={11} />
          </Link>
        </div>
      </div>

      {effectiveTab === 'notifications' ? (
        notifications.length === 0 ? (
          <p className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
            {t('dashboard.no_notifications')}
          </p>
        ) : (
          <div className="space-y-2">
            {notifications.map((notif) => {
              const ts = notif.created_at ? Date.parse(notif.created_at) : NaN
              const timeStr = Number.isFinite(ts) ? formatEpochInTz(ts, timezone, locale, true) : ''
              return (
                <div
                  key={notif.id}
                  className="flex items-start justify-between gap-2.5 p-2.5 rounded-2xl bg-pastel-pink/10 dark:bg-dream-bg/60 border border-pastel-pink/25 dark:border-dream-border"
                >
                  <div className="flex items-start gap-2.5 min-w-0">
                    <div className="mt-0.5 shrink-0">
                      <NotificationTypeIcon notif={notif} rest={parseNotificationDetail(notif.detail || '').rest} />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-gray-800 dark:text-white truncate">
                        {resolveNotificationText(notif.title, t)}
                      </p>
                      {notif.message && (
                        <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 truncate">
                          {resolveNotificationText(notif.message, t)}
                        </p>
                      )}
                    </div>
                  </div>
                  {timeStr && (
                    <span className="text-xs font-semibold text-gray-400 dark:text-gray-400 shrink-0">
                      {timeStr}
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        )
      ) : auditLogs.length === 0 ? (
        <p className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
          {t('dashboard.no_audit_logs')}
        </p>
      ) : (
        <div className="space-y-2">
          {auditLogs.map((log) => {
            const ts = log.timestamp ? Date.parse(log.timestamp) : NaN
            const timeStr = Number.isFinite(ts) ? formatEpochInTz(ts, timezone, locale, true) : ''
            const actionKey = `audit.actions.${log.action}`
            const translatedAction = t(actionKey)
            const actionLabel = translatedAction !== actionKey ? translatedAction : log.action
            return (
              <div
                key={log.id}
                className="flex items-center justify-between gap-2.5 p-2.5 rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg/60 border border-pastel-blue/25 dark:border-dream-border"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="shrink-0">
                    <AuditActionIcon action={log.action} size={14} />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-gray-800 dark:text-white truncate">
                      {actionLabel} {log.target ? `· ${log.target}` : ''}
                    </p>
                    <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 truncate">
                      {log.actor_name}
                    </p>
                  </div>
                </div>
                {timeStr && (
                  <span className="text-xs font-semibold text-gray-400 dark:text-gray-400 shrink-0">
                    {timeStr}
                  </span>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

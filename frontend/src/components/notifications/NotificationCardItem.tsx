// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One notification: what happened, where and when, and what can be done about it. Used by the bell and the page.
 * JA: 通知 1 件。何が、どこで、いつ起きたかと、できることを表示する。ベルのメニューと通知の画面で共用する。
 */
import Link from 'next/link'
import { Code2, MailOpen, RotateCcw, Trash2 } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { cn } from '@/lib/utils'
import NotificationCardActions, { type NotificationCardActionsProps } from './NotificationCardActions'
import NotificationCrashSummary from './NotificationCrashSummary'
import { NotificationTypeIcon } from './NotificationMetaBadges'
import NotificationProgressSection from './NotificationProgressSection'
import { getNotificationTone, parseNotificationDetail, resolveNotificationText } from './notificationHelpers'

interface Props extends Omit<NotificationCardActionsProps, 'rest'> {
  serverLabel?: string
  timestampLabel?: string
  detailExpanded: boolean
  canDelete?: boolean
  isDeleting?: boolean
  onToggleDetail: () => void
  onDelete?: () => void
}

const OPEN_LINK = 'text-left text-sm font-bold text-amber-700 underline decoration-dotted dark:text-dream-neon-yellow'

export default function NotificationCardItem({
  serverLabel, timestampLabel, detailExpanded, canDelete = false, isDeleting = false, onToggleDetail, onDelete, ...actions
}: Props) {
  const { notif, t, onMarkRead, onRetry, isRetrying, onClose } = actions
  const { sub, rest } = parseNotificationDetail(notif.detail || '')
  const active = getNotificationTone(notif, rest) === 'running'
  const serverName = serverLabel || (typeof rest.server_name === 'string' ? rest.server_name : '')
  const warnings = Number(rest.warnings_count) || 0
  const sanitized = Number(rest.sanitized_count) || 0
  const hasDetail = Object.keys(rest).length > 0
  // EN: "Done" is the normal case, so only the other outcomes are spelled out.
  // JA: 完了は普通のことなので書かず、それ以外の結果だけを文字で示す。
  const showStatus = notif.status !== 'success' && notif.type !== 'automation_confirmation'

  return (
    <article className={cn('flex gap-3 px-4 py-3.5', !notif.is_read && 'bg-pastel-blue/15 dark:bg-dream-bg/50')}>
      <NotificationTypeIcon notif={notif} rest={rest} />
      <div className="min-w-0 flex-1 space-y-1.5">
        <div>
          <h3 className="flex items-start gap-2 text-sm font-bold text-gray-800 dark:text-white">
            <span className="min-w-0 break-words">{resolveNotificationText(notif.title, t)}</span>
            {!notif.is_read && <span role="img" aria-label={t('notifications.unread')} title={t('notifications.unread')} className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full bg-pink-500" />}
          </h3>
          <p className="flex flex-wrap items-center gap-x-2 text-xs text-gray-600 dark:text-gray-300">
            {showStatus && <span className="font-bold">{t(`notifications.status_${notif.status}`)}</span>}
            {serverName && (notif.server_id
              ? <Link href={`/servers/${notif.server_id}`} onClick={onClose} className="font-bold text-blue-700 hover:underline dark:text-dream-neon-blue">{serverName}</Link>
              : <span className="font-bold">{serverName}</span>)}
            {timestampLabel && <time dateTime={notif.created_at} className="tabular-nums">{timestampLabel}</time>}
          </p>
        </div>

        {active && <NotificationProgressSection progress={notif.progress} cancelling={notif.status === 'cancelling'} sub={sub} t={t} />}
        {notif.message && <p className="break-words text-sm text-gray-700 dark:text-gray-200">{resolveNotificationText(notif.message, t)}</p>}
        {notif.type === 'server_crash' && <NotificationCrashSummary rest={rest} t={t} />}
        {notif.type === 'import' && notif.status === 'success' && (rest.server_name || rest.port != null) && (
          <p className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('import.notif_summary', { name: String(rest.server_name || ''), port: Number(rest.port || 0) })}</p>
        )}
        {notif.type === 'import' && (warnings > 0 || sanitized > 0) && (
          <button type="button" onClick={onToggleDetail} className={OPEN_LINK}>{t('import.notif_warnings', { warnings, sanitized })}</button>
        )}

        <NotificationCardActions {...actions} rest={rest} />

        {detailExpanded && hasDetail && (
          <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-all rounded-2xl bg-pastel-blue/15 p-3 font-mono text-xs text-gray-700 dark:bg-dream-bg dark:text-gray-200">{JSON.stringify(rest, null, 2)}</pre>
        )}
      </div>
      <ActionMenu
        className="-mr-1.5 self-start border-transparent bg-transparent shadow-none"
        items={[
          { key: 'read', label: t('notifications.mark_read'), icon: MailOpen, onSelect: onMarkRead, hidden: Boolean(notif.is_read) || !onMarkRead },
          { key: 'retry', label: t('common.retry'), icon: RotateCcw, onSelect: () => onRetry(rest), disabled: isRetrying, hidden: notif.status !== 'failed' || Boolean(rest.retry_endpoint) },
          { key: 'detail', label: t(detailExpanded ? 'notifications.hide_raw_detail' : 'notifications.show_raw_detail'), icon: Code2, onSelect: onToggleDetail, hidden: !hasDetail },
          { key: 'delete', label: t('common.delete'), icon: Trash2, onSelect: onDelete, danger: true, disabled: isDeleting, hidden: !canDelete || !onDelete || active },
        ]}
      />
    </article>
  )
}

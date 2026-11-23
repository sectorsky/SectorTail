'use client'

/**
 * EN: Individual notification card inside the NotificationCenter with progress bars, approvals, cancel, and retry controls.
 * JA: 通知センター内の各通知カード（進捗バー、承認・拒否、キャンセル、再試行操作に対応）。
 */

import { motion } from 'framer-motion'
import Link from 'next/link'
import {
  AlertCircle, Ban, CheckCircle2, ExternalLink, FolderUp, Loader2, Play, X,
} from 'lucide-react'
import {
  formatNotificationEta,
  getNotificationStatusTone,
  isEventNotification,
  parseNotificationDetail,
  resolveNotificationText,
  type NotificationItem,
} from './notificationHelpers'
import { NotificationServerBadge, NotificationTypeIcon } from './NotificationMetaBadges'

function ProgressBar({
  progress,
  status,
  variant = 'main',
}: {
  progress: number
  status: string
  variant?: 'main' | 'sub'
}) {
  const color =
    status === 'success' ? 'from-green-300 to-green-400' :
    status === 'failed' ? 'from-red-300 to-red-400' :
    status === 'cancelled' ? 'from-gray-300 to-gray-400' :
    status === 'cancelling' ? 'from-amber-300 to-amber-400' :
    variant === 'sub' ? 'from-pastel-pink to-pastel-blue' :
    'from-pastel-blue to-pastel-pink'

  return (
    <div className={`relative ${variant === 'sub' ? 'h-1.5' : 'h-2'} w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg`}>
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
        transition={{ duration: 0.25, ease: 'easeOut' }}
        className={`h-full rounded-full bg-gradient-to-r ${color}`}
      />
    </div>
  )
}

interface Props {
  notif: NotificationItem
  serverLabel?: string
  detailExpanded: boolean
  isCancelling: boolean
  decidedConfirmation?: 'approved' | 'rejected'
  isDecidingConfirmation: boolean
  decidedProposal?: 'approved' | 'rejected'
  isDecidingProposal: boolean
  isRetrying: boolean
  t: (k: string, p?: any) => string
  onToggleDetail: () => void
  onMarkRead?: () => void
  onCancel: () => void
  onConfirmationDecision: (confirmationId: string, approve: boolean) => void
  onProposalDecision: (incidentId: string, decision: 'approve' | 'reject', proposalAction?: string) => void
  onRetry: (rest: Record<string, any>) => void
  onNavigate: (href: string) => void
  onClose: () => void
}

export default function NotificationCardItem({
  notif,
  serverLabel,
  detailExpanded,
  isCancelling,
  decidedConfirmation,
  isDecidingConfirmation,
  decidedProposal,
  isDecidingProposal,
  isRetrying,
  t,
  onToggleDetail,
  onMarkRead,
  onCancel,
  onConfirmationDecision,
  onProposalDecision,
  onRetry,
  onNavigate,
  onClose,
}: Props) {
  const tr = (raw: string) => resolveNotificationText(raw, t)
  const { sub, rest } = parseNotificationDetail(notif.detail || '')
  const isEventCard = isEventNotification(notif)
  const resolvedServerName = serverLabel || (typeof rest.server_name === 'string' ? rest.server_name : '')
  const confirmationState = decidedConfirmation
    || (rest.decision === 'approved' || rest.decision === 'rejected' || rest.decision === 'expired'
      ? String(rest.decision)
      : notif.status === 'success'
        ? 'approved'
        : notif.status === 'cancelled'
          ? 'rejected'
          : notif.status === 'failed'
            ? 'expired'
            : undefined)
  const isCancellable = (notif.status === 'running' || notif.status === 'cancelling')
    && (notif.type === 'backup' || notif.type === 'restore') && !!notif.server_id
  const showSub = (notif.status === 'running' || notif.status === 'cancelling') && typeof sub.sub_progress === 'number'
  const subLabel = sub.sub_label_key ? (t(sub.sub_label_key, sub.sub_label_params || {}) || sub.sub_label_key) : ''
  const showTaskCount = typeof sub.task_index === 'number' && typeof sub.task_total === 'number' && sub.task_total > 0
  const etaText = showSub && typeof sub.sub_eta_seconds === 'number' ? formatNotificationEta(sub.sub_eta_seconds, t) : ''
  const proposalAction = typeof rest.proposal_action === 'string'
    ? rest.proposal_action
    : (notif.title.includes('backup_proposal') ? 'backup_proposal' : notif.title.includes('restart_proposal') ? 'restart_proposal' : '')
  const proposalState = decidedProposal || (rest.decision === 'approved' || rest.decision === 'rejected' ? rest.decision : undefined)
  const incidentId = typeof rest.incident_id === 'string' ? rest.incident_id : ''
  const statusTone = getNotificationStatusTone(notif, rest)

  const handleCardInteract = () => {
    if (!notif.is_read) onMarkRead?.()
    onToggleDetail()
  }

  return (
    <motion.div layout initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className={`space-y-2 rounded-2xl border p-3 ${statusTone}`}>
      <div className="flex cursor-pointer items-center justify-between gap-2" onClick={handleCardInteract}>
        <div className="flex min-w-0 items-center gap-2">
          {!notif.is_read && (
            <span className="h-2 w-2 shrink-0 rounded-full bg-pastel-pink" aria-label={t('notifications.unread')} title={t('notifications.unread')} />
          )}
          <NotificationTypeIcon type={notif.type} />
          {notif.status === 'running' && <Loader2 size={13} className="shrink-0 animate-spin text-blue-400" />}
          {notif.status === 'cancelling' && <Loader2 size={13} className="shrink-0 animate-spin text-amber-500" />}
          {notif.status === 'success' && <CheckCircle2 size={13} className="shrink-0 text-green-500" />}
          {notif.status === 'failed' && <AlertCircle size={13} className="shrink-0 text-red-500" />}
          {notif.status === 'cancelled' && <Ban size={13} className="shrink-0 text-gray-400" />}
          <span className="truncate text-sm font-bold text-gray-700 dark:text-white">{tr(notif.title)}</span>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <span className="rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-black uppercase text-gray-500 dark:bg-dream-surface dark:text-gray-300">
            {t(`notifications.status_${notif.status}`)}
          </span>
          {!isEventCard && (
            <span className="text-xs font-black text-gray-500">{notif.progress}%</span>
          )}
        </div>
      </div>

      {resolvedServerName && (
        <div className="flex items-center">
          <NotificationServerBadge
            serverId={notif.server_id}
            serverName={resolvedServerName}
            onNavigateClick={onClose}
            surfaceTone="light"
          />
        </div>
      )}

      {!isEventCard && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[10px] font-bold text-gray-500 dark:text-gray-300">
            <span>
              {t('notifications.overall_progress')}
              {showTaskCount && <> · {t('notifications.task_count', { current: sub.task_index, total: sub.task_total })}</>}
            </span>
          </div>
          <ProgressBar progress={notif.progress} status={notif.status} variant="main" />
        </div>
      )}

      {showSub && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[10px] font-bold text-pink-500/80 dark:text-pink-300/80">
            <span className="truncate">{subLabel || t('notifications.current_task')}</span>
            <span className="ml-2 flex shrink-0 items-center gap-2">
              {etaText && <span className="text-gray-400">{t('notifications.eta_label')}: {etaText}</span>}
              <span>{Math.max(0, Math.min(100, sub.sub_progress || 0))}%</span>
            </span>
          </div>
          <ProgressBar progress={sub.sub_progress || 0} status={notif.status} variant="sub" />
        </div>
      )}

      {notif.message && <p className="break-all text-xs text-gray-500 dark:text-gray-400">{tr(notif.message)}</p>}

      {notif.type === 'import' && notif.status === 'success' && (rest.server_name || rest.port != null) && (
        <p className="text-xs font-bold text-teal-600 dark:text-teal-300">
          {t('import.notif_summary', { name: String(rest.server_name || ''), port: Number(rest.port || 0) })}
        </p>
      )}
      {notif.type === 'import' && ((Number(rest.warnings_count) || 0) > 0 || (Number(rest.sanitized_count) || 0) > 0) && (
        <button type="button" onClick={(ev) => { ev.stopPropagation(); onToggleDetail() }}
          className="text-left text-[11px] font-bold text-amber-600 underline decoration-dotted dark:text-amber-300">
          {t('import.notif_warnings', { warnings: Number(rest.warnings_count) || 0, sanitized: Number(rest.sanitized_count) || 0 })}
        </button>
      )}
      {notif.type === 'import' && notif.status === 'success' && notif.server_id && (
        <Link href={`/servers/${notif.server_id}`} onClick={(ev) => { ev.stopPropagation(); onClose() }}
          className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-500 hover:underline">
          <ExternalLink size={11} /> {t('import.notif_open_server')}
        </Link>
      )}

      {detailExpanded && Object.keys(rest).length > 0 && (
        <div className="mt-2 break-all whitespace-pre-wrap rounded-xl bg-white/50 p-2 font-mono text-xs text-gray-600 dark:bg-black/20 dark:text-gray-300">
          {JSON.stringify(rest, null, 2)}
        </div>
      )}

      {isCancellable && (
        <div className="flex gap-2 pt-1">
          <button type="button" onClick={(ev) => { ev.stopPropagation(); onCancel() }} disabled={isCancelling || notif.status === 'cancelling'}
            className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-amber-600 shadow-sm hover:bg-amber-50 disabled:opacity-40 dark:bg-gray-800 dark:text-amber-300">
            <Ban size={12} /> {notif.status === 'cancelling' ? t('notifications.status_cancelling') : t('notifications.cancel')}
          </button>
        </div>
      )}

      {notif.type === 'schedule_confirmation' && typeof rest.confirmation_id === 'string' && rest.confirmation_id && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {confirmationState ? (
            <span className="rounded-lg bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 dark:bg-dream-surface dark:text-gray-300">
              {confirmationState === 'approved'
                ? t('scheduler.confirmation_approved')
                : confirmationState === 'rejected'
                  ? t('scheduler.confirmation_rejected')
                  : t('scheduler.confirmation_expired')}
            </span>
          ) : (
            <>
              <button type="button" disabled={isDecidingConfirmation}
                onClick={(ev) => { ev.stopPropagation(); onConfirmationDecision(String(rest.confirmation_id), true) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-emerald-600 shadow-sm hover:bg-emerald-50 disabled:opacity-40 dark:bg-gray-800 dark:text-emerald-300">
                <CheckCircle2 size={12} /> {t('scheduler.confirmation_approve')}
              </button>
              <button type="button" disabled={isDecidingConfirmation}
                onClick={(ev) => { ev.stopPropagation(); onConfirmationDecision(String(rest.confirmation_id), false) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-rose-600 shadow-sm hover:bg-rose-50 disabled:opacity-40 dark:bg-gray-800 dark:text-rose-300">
                <X size={12} /> {t('scheduler.confirmation_reject')}
              </button>
            </>
          )}
        </div>
      )}

      {notif.type === 'alert' && incidentId && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {proposalAction && (proposalState ? (
            <span className="rounded-lg bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 dark:bg-dream-surface dark:text-gray-300">
              {proposalState === 'approved' ? t('alerts.proposal_approved') : t('alerts.proposal_rejected')}
            </span>
          ) : (
            <>
              <button type="button" disabled={isDecidingProposal}
                onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onProposalDecision(incidentId, 'approve', proposalAction) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-emerald-600 shadow-sm hover:bg-emerald-50 disabled:opacity-40 dark:bg-gray-800 dark:text-emerald-300">
                <CheckCircle2 size={12} /> {t('alerts.proposal_approve_btn')}
              </button>
              <button type="button" disabled={isDecidingProposal}
                onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onProposalDecision(incidentId, 'reject', proposalAction) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-rose-600 shadow-sm hover:bg-rose-50 disabled:opacity-40 dark:bg-gray-800 dark:text-rose-300">
                <X size={12} /> {t('alerts.proposal_reject_btn')}
              </button>
            </>
          ))}
          <Link href={`/alerts/incidents/${incidentId}`} onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onClose() }}
            className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-500 hover:underline">
            <ExternalLink size={11} /> {t('alerts.open_incident')}
          </Link>
        </div>
      )}

      {notif.type === 'import' && (notif.status === 'running' || notif.status === 'cancelling') && (
        <div className="flex gap-2 pt-1">
          <button type="button" onClick={(ev) => { ev.stopPropagation(); onNavigate('/servers?openImport=1') }}
            className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-blue-600 shadow-sm hover:bg-blue-50 dark:bg-gray-800 dark:text-blue-300">
            <FolderUp size={12} /> {t('import.btn')}
          </button>
        </div>
      )}

      {detailExpanded && notif.status === 'failed' && (
        <div className="mt-2 flex gap-2">
          <button type="button" disabled={isRetrying} onClick={(ev) => { ev.stopPropagation(); onRetry(rest) }}
            className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-gray-600 shadow-sm hover:bg-gray-50 disabled:opacity-40 dark:bg-gray-800 dark:text-gray-300">
            <Play size={12} /> {isRetrying ? t('common.loading') : t('common.retry')}
          </button>
        </div>
      )}
    </motion.div>
  )
}

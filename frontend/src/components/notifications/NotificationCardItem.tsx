'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Individual notification card inside the NotificationCenter with progress bars, approvals, cancel, and retry controls.
 * JA: 通知センター内の各通知カード（進捗バー、承認・拒否、キャンセル、再試行操作に対応）。
 */

import { motion } from 'framer-motion'
import Link from 'next/link'
import {
  AlertCircle, Ban, CheckCircle2, ExternalLink, Loader2,
} from 'lucide-react'
import {
  formatNotificationEta,
  getNotificationStatusTone,
  isEventNotification,
  parseNotificationDetail,
  resolveNotificationText,
  type NotificationItem,
} from './notificationHelpers'
import NotificationCardActions from './NotificationCardActions'
import NotificationCrashSummary from './NotificationCrashSummary'
import { NotificationServerBadge, NotificationTypeIcon } from './NotificationMetaBadges'
import NotificationProgressSection from './NotificationProgressSection'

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
  canDelete?: boolean
  isDeleting?: boolean
  /**
   * EN: Display density profile optimizing spacing and header metadata for popover or full page.
   * JA: ヘッダーポップオーバー用と通知一覧ページ用の表示レイアウトを切り替えるモード。
   */
  layout?: 'popover' | 'page'
  /**
   * EN: Formatted timestamp string shown inline in full-page notification headers.
   * JA: 通知一覧ページ表示時にカードヘッダーへ統合表示する整形済み日時文字列。
   */
  timestampLabel?: string
  t: (k: string, p?: any) => string
  onToggleDetail: () => void
  onMarkRead?: () => void
  onCancel: () => void
  onConfirmationDecision: (confirmationId: string, approve: boolean) => void
  onProposalDecision: (incidentId: string, decision: 'approve' | 'reject', proposalAction?: string) => void
  onRetry: (rest: Record<string, any>) => void
  onDelete?: () => void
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
  layout = 'popover',
  timestampLabel,
  canDelete = false,
  isDeleting = false,
  t,
  onToggleDetail,
  onMarkRead,
  onCancel,
  onConfirmationDecision,
  onProposalDecision,
  onRetry,
  onDelete,
  onNavigate,
  onClose,
}: Props) {
  const tr = (raw: string) => resolveNotificationText(raw, t)
  const { sub, rest } = parseNotificationDetail(notif.detail || '')
  const isEventCard = isEventNotification(notif)
  const isPageLayout = layout === 'page'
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
    && (notif.type === 'backup' || notif.type === 'restore' || notif.type === 'server') && !!notif.server_id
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
  const hasDetailMeta = Object.keys(rest).length > 0

  const handleCardInteract = () => {
    if (!notif.is_read) onMarkRead?.()
    onToggleDetail()
  }

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      className={`space-y-2 rounded-2xl border ${isPageLayout ? 'p-3.5 sm:p-4 shadow-xs' : 'p-3'} ${statusTone}`}
    >
      <div
        className={`flex cursor-pointer justify-between gap-2 ${isPageLayout ? 'flex-wrap items-center' : 'items-center'}`}
        onClick={handleCardInteract}
      >
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
          {!notif.is_read && (
            <span className="h-2 w-2 shrink-0 rounded-full bg-pastel-pink" aria-label={t('notifications.unread')} title={t('notifications.unread')} />
          )}
          <NotificationTypeIcon type={notif.type} />
          {notif.status === 'running' && <Loader2 size={13} className="shrink-0 animate-spin text-blue-400" />}
          {notif.status === 'cancelling' && <Loader2 size={13} className="shrink-0 animate-spin text-amber-500" />}
          {notif.status === 'success' && <CheckCircle2 size={13} className="shrink-0 text-green-500" />}
          {notif.status === 'failed' && <AlertCircle size={13} className="shrink-0 text-red-500" />}
          {notif.status === 'cancelled' && <Ban size={13} className="shrink-0 text-gray-400" />}
          <span className="truncate max-w-full text-sm font-bold text-gray-700 dark:text-white">{tr(notif.title)}</span>
          {isPageLayout && resolvedServerName && (
            <span className="hidden sm:inline-flex">
              <NotificationServerBadge
                serverId={notif.server_id}
                serverName={resolvedServerName}
                onNavigateClick={onClose}
                surfaceTone="light"
              />
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <span className="rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-black uppercase text-gray-500 dark:bg-dream-surface dark:text-gray-300">
            {t(`notifications.status_${notif.status}`)}
          </span>
          {!isEventCard && (
            <span className="text-xs font-black text-gray-500 dark:text-gray-300">{notif.progress}%</span>
          )}
          {isPageLayout && timestampLabel && (
            <span className="text-[11px] font-semibold text-gray-400 dark:text-gray-400 whitespace-nowrap">
              {timestampLabel}
            </span>
          )}
        </div>
      </div>

      {resolvedServerName && (
        <div className={isPageLayout ? 'flex items-center sm:hidden' : 'flex items-center'}>
          <NotificationServerBadge
            serverId={notif.server_id}
            serverName={resolvedServerName}
            onNavigateClick={onClose}
            surfaceTone="light"
          />
        </div>
      )}

      <NotificationProgressSection
        progress={notif.progress}
        status={notif.status}
        isEventCard={isEventCard}
        showSub={showSub}
        subLabel={subLabel}
        showTaskCount={showTaskCount}
        taskIndex={sub.task_index}
        taskTotal={sub.task_total}
        subProgress={sub.sub_progress}
        etaText={etaText}
        t={t}
      />

      {notif.message && <p className="break-all text-xs leading-relaxed text-gray-500 dark:text-gray-400">{tr(notif.message)}</p>}

      <NotificationCrashSummary notif={notif} rest={rest} t={t} onClose={onClose} />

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

      {detailExpanded && hasDetailMeta && (
        <div className="mt-2 break-all whitespace-pre-wrap rounded-xl bg-white/50 p-2 font-mono text-xs text-gray-600 dark:bg-black/20 dark:text-gray-300">
          {JSON.stringify(rest, null, 2)}
        </div>
      )}

      <NotificationCardActions
        notif={notif}
        rest={rest}
        detailExpanded={detailExpanded}
        isPageLayout={isPageLayout}
        hasDetailMeta={hasDetailMeta}
        isCancellable={isCancellable}
        isCancelling={isCancelling}
        confirmationState={confirmationState}
        isDecidingConfirmation={isDecidingConfirmation}
        proposalAction={proposalAction}
        proposalState={proposalState}
        incidentId={incidentId}
        isDecidingProposal={isDecidingProposal}
        isRetrying={isRetrying}
        canDelete={canDelete}
        isDeleting={isDeleting}
        t={t}
        onToggleDetail={onToggleDetail}
        onMarkRead={onMarkRead}
        onCancel={onCancel}
        onConfirmationDecision={onConfirmationDecision}
        onProposalDecision={onProposalDecision}
        onRetry={onRetry}
        onDelete={onDelete}
        onNavigate={onNavigate}
        onClose={onClose}
      />
    </motion.div>
  )
}

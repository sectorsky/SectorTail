'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Action buttons and detail toggle footer extracted from NotificationCardItem.
 * JA: NotificationCardItem から分離した承認・キャンセル・再試行・詳細開閉フッターコンポーネント。
 */

import Link from 'next/link'
import { Ban, CheckCircle2, Code2, ExternalLink, FolderUp, Play, Trash2, X } from 'lucide-react'
import { type NotificationItem } from './notificationHelpers'

interface NotificationCardActionsProps {
  notif: NotificationItem
  rest: Record<string, any>
  detailExpanded: boolean
  isPageLayout: boolean
  hasDetailMeta: boolean
  isCancellable: boolean
  isCancelling: boolean
  confirmationState?: string
  isDecidingConfirmation: boolean
  proposalAction: string
  proposalState?: string
  incidentId: string
  isDecidingProposal: boolean
  isRetrying: boolean
  canDelete?: boolean
  isDeleting?: boolean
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

/**
 * EN: Render job cancellation, schedule confirmation, alert approval, retry, and detail controls inside notification cards.
 * JA: 通知カード内のジョブ中断、スケジュール承認、アラート対策承認、再試行および詳細開閉コントロールを描画する。
 */
export default function NotificationCardActions({
  notif,
  rest,
  detailExpanded,
  isPageLayout,
  hasDetailMeta,
  isCancellable,
  isCancelling,
  confirmationState,
  isDecidingConfirmation,
  proposalAction,
  proposalState,
  incidentId,
  isDecidingProposal,
  isRetrying,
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
}: NotificationCardActionsProps) {
  const hasRetryEndpoint = typeof rest.retry_endpoint === 'string' && rest.retry_endpoint.startsWith('/')
  // EN: Surface retry controls immediately on failed actionable notifications without requiring raw JSON expansion.
  // JA: retry_endpoint を持つ失敗通知では詳細データ展開前でも即座に再試行できるよう表示する。
  const canRetry = (notif.status === 'failed' && hasRetryEndpoint)
    || (detailExpanded && (notif.status === 'failed' || (notif.status === 'cancelled' && hasRetryEndpoint)))
  const showDelete = Boolean(canDelete && onDelete)
  return (
    <>
      {isCancellable && (
        <div className="flex gap-2 pt-1">
          <button
            type="button"
            onClick={(ev) => { ev.stopPropagation(); onCancel() }}
            disabled={isCancelling || notif.status === 'cancelling'}
            className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-amber-600 shadow-sm hover:bg-amber-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-amber-300"
          >
            <Ban size={12} /> {notif.status === 'cancelling' ? t('notifications.status_cancelling') : t('notifications.cancel')}
          </button>
        </div>
      )}

      {notif.type === 'automation_confirmation' && typeof rest.confirmation_id === 'string' && rest.confirmation_id && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          {confirmationState ? (
            <span className="rounded-lg bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 dark:bg-dream-surface dark:text-gray-300">
              {confirmationState === 'approved'
                ? t('automation.confirmation_approved')
                : confirmationState === 'rejected'
                  ? t('automation.confirmation_rejected')
                  : t('automation.confirmation_expired')}
            </span>
          ) : (
            <>
              <button
                type="button"
                disabled={isDecidingConfirmation}
                onClick={(ev) => { ev.stopPropagation(); onConfirmationDecision(String(rest.confirmation_id), true) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-emerald-600 shadow-sm hover:bg-emerald-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-emerald-300"
              >
                <CheckCircle2 size={12} /> {t('automation.confirmation_approve')}
              </button>
              <button
                type="button"
                disabled={isDecidingConfirmation}
                onClick={(ev) => { ev.stopPropagation(); onConfirmationDecision(String(rest.confirmation_id), false) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-rose-600 shadow-sm hover:bg-rose-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-rose-300"
              >
                <X size={12} /> {t('automation.confirmation_reject')}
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
              <button
                type="button"
                disabled={isDecidingProposal}
                onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onProposalDecision(incidentId, 'approve', proposalAction) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-emerald-600 shadow-sm hover:bg-emerald-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-emerald-300"
              >
                <CheckCircle2 size={12} /> {t('alerts.proposal_approve_btn')}
              </button>
              <button
                type="button"
                disabled={isDecidingProposal}
                onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onProposalDecision(incidentId, 'reject', proposalAction) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-rose-600 shadow-sm hover:bg-rose-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-rose-300"
              >
                <X size={12} /> {t('alerts.proposal_reject_btn')}
              </button>
            </>
          ))}
          <Link
            href={`/alerts/incidents/${incidentId}`}
            onClick={(ev) => { ev.stopPropagation(); if (!notif.is_read) onMarkRead?.(); onClose() }}
            className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-500 hover:underline"
          >
            <ExternalLink size={11} /> {t('alerts.open_incident')}
          </Link>
        </div>
      )}

      {notif.type === 'import' && (notif.status === 'running' || notif.status === 'cancelling') && (
        <div className="flex gap-2 pt-1">
          <button
            type="button"
            onClick={(ev) => { ev.stopPropagation(); onNavigate('/servers?openImport=1') }}
            className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-blue-600 shadow-sm hover:bg-blue-50 dark:bg-gray-800 dark:text-blue-300"
          >
            <FolderUp size={12} /> {t('import.btn')}
          </button>
        </div>
      )}

      {(canRetry || showDelete || (isPageLayout && hasDetailMeta)) && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-pastel-blue/15 pt-2 dark:border-dream-border/50">
          <div className="flex flex-wrap items-center gap-2">
            {canRetry && (
              <button
                type="button"
                disabled={isRetrying}
                onClick={(ev) => { ev.stopPropagation(); onRetry(rest) }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-gray-600 shadow-sm hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-gray-800 dark:text-gray-300"
              >
                <Play size={12} /> {isRetrying ? t('common.loading') : t('common.retry')}
              </button>
            )}
            {showDelete && (
              <button
                type="button"
                disabled={isDeleting}
                onClick={(ev) => { ev.stopPropagation(); onDelete?.() }}
                className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-red-600 shadow-sm hover:bg-red-50 disabled:opacity-40 disabled:cursor-not-allowed dark:bg-dream-surface dark:text-red-300 dark:hover:bg-red-950/40"
              >
                <Trash2 size={12} /> {isDeleting ? t('common.loading') : t('common.delete')}
              </button>
            )}
          </div>
          {isPageLayout && hasDetailMeta && (
            <button
              type="button"
              onClick={(ev) => {
                ev.stopPropagation()
                onToggleDetail()
              }}
              className="ml-auto inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold text-pastel-blue hover:bg-pastel-blue/10 hover:underline dark:text-dream-neon-blue dark:hover:bg-dream-surface/60"
            >
              <Code2 size={11} />
              {t(detailExpanded ? 'notifications.hide_raw_detail' : 'notifications.show_raw_detail')}
            </button>
          )}
        </div>
      )}
    </>
  )
}

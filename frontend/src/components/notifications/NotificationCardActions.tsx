// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Buttons that answer or continue a notification: approve or decline, cancel, retry, and open the related page.
 * JA: 通知への返事や続きの操作。承認と却下、中止、再試行、関連する画面を開くボタンを表示する。
 */
import Link from 'next/link'
import { Ban, Check, ChevronRight, FolderUp, RotateCcw, X } from 'lucide-react'
import type { NotificationItem } from './notificationHelpers'

type Translate = (k: string, p?: any) => string

interface DecisionProps {
  state?: string
  stateLabel: string
  busy: boolean
  approveLabel: string
  rejectLabel: string
  onDecide: (approve: boolean) => void
}

function Decision({ state, stateLabel, busy, approveLabel, rejectLabel, onDecide }: DecisionProps) {
  if (state) return <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{stateLabel}</span>
  return (
    <>
      <button type="button" disabled={busy} onClick={() => onDecide(true)} className="btn-puffy inline-flex min-h-10 items-center gap-1.5 px-4 text-sm disabled:opacity-50">
        <Check size={16} aria-hidden="true" /> {approveLabel}
      </button>
      <button type="button" disabled={busy} onClick={() => onDecide(false)} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm disabled:opacity-50">
        <X size={16} aria-hidden="true" /> {rejectLabel}
      </button>
    </>
  )
}

export interface NotificationCardActionsProps {
  notif: NotificationItem
  rest: Record<string, any>
  decidedConfirmation?: 'approved' | 'rejected'
  isDecidingConfirmation: boolean
  decidedProposal?: 'approved' | 'rejected'
  isDecidingProposal: boolean
  isCancelling: boolean
  isRetrying: boolean
  t: Translate
  onMarkRead?: () => void
  onCancel: () => void
  onConfirmationDecision: (confirmationId: string, approve: boolean) => void
  onProposalDecision: (incidentId: string, decision: 'approve' | 'reject', proposalAction?: string) => void
  onRetry: (rest: Record<string, any>) => void
  onNavigate: (href: string) => void
  onClose: () => void
}

const CONFIRMATION_BY_STATUS: Record<string, string> = { success: 'approved', cancelled: 'rejected', failed: 'expired' }
const PROPOSALS = ['backup_proposal', 'restart_proposal']

export default function NotificationCardActions({
  notif, rest, decidedConfirmation, isDecidingConfirmation, decidedProposal, isDecidingProposal, isCancelling, isRetrying,
  t, onMarkRead, onCancel, onConfirmationDecision, onProposalDecision, onRetry, onNavigate, onClose,
}: NotificationCardActionsProps) {
  const active = notif.status === 'running' || notif.status === 'cancelling'
  const canCancel = active && ['backup', 'restore', 'server'].includes(notif.type) && Boolean(notif.server_id)
  const canRetry = (notif.status === 'failed' || notif.status === 'cancelled') && typeof rest.retry_endpoint === 'string' && rest.retry_endpoint.startsWith('/')
  const confirmationId = notif.type === 'automation_confirmation' && typeof rest.confirmation_id === 'string' ? rest.confirmation_id : ''
  const confirmationState = decidedConfirmation
    ?? (['approved', 'rejected', 'expired'].includes(rest.decision) ? String(rest.decision) : CONFIRMATION_BY_STATUS[notif.status])
  const incidentId = notif.type === 'alert' && typeof rest.incident_id === 'string' ? rest.incident_id : ''
  const proposal = typeof rest.proposal_action === 'string' ? rest.proposal_action : PROPOSALS.find((name) => notif.title.includes(name)) ?? ''
  const proposalState = decidedProposal ?? (['approved', 'rejected'].includes(rest.decision) ? String(rest.decision) : undefined)
  const imported = notif.type === 'import' && notif.status === 'success' && Boolean(notif.server_id)
  const crashed = notif.type === 'server_crash' && Boolean(notif.server_id)
  const importing = notif.type === 'import' && active
  if (!(canCancel || canRetry || confirmationId || incidentId || imported || crashed || importing)) return null

  const markRead = () => { if (!notif.is_read) onMarkRead?.() }
  const pageLink = (href: string, label: string) => (
    <Link href={href} onClick={() => { markRead(); onClose() }} className="inline-flex min-h-10 items-center gap-0.5 rounded-xl px-2 text-sm font-bold text-blue-700 hover:underline dark:text-dream-neon-blue">
      {label} <ChevronRight size={16} aria-hidden="true" />
    </Link>
  )

  return (
    <div className="flex flex-wrap items-center gap-2 pt-1">
      {confirmationId && (
        <Decision
          state={confirmationState}
          stateLabel={confirmationState ? t(`automation.confirmation_${confirmationState}`) : ''}
          busy={isDecidingConfirmation}
          approveLabel={t('automation.confirmation_approve')}
          rejectLabel={t('automation.confirmation_reject')}
          onDecide={(approve) => onConfirmationDecision(confirmationId, approve)}
        />
      )}
      {incidentId && proposal && (
        <Decision
          state={proposalState}
          stateLabel={proposalState === 'approved' ? t('alerts.proposal_approved') : t('alerts.proposal_rejected')}
          busy={isDecidingProposal}
          approveLabel={t('alerts.proposal_approve_btn')}
          rejectLabel={t('alerts.proposal_reject_btn')}
          onDecide={(approve) => { markRead(); onProposalDecision(incidentId, approve ? 'approve' : 'reject', proposal) }}
        />
      )}
      {canRetry && (
        <button type="button" disabled={isRetrying} onClick={() => onRetry(rest)} className="btn-puffy inline-flex min-h-10 items-center gap-1.5 px-4 text-sm disabled:opacity-50">
          <RotateCcw size={16} aria-hidden="true" /> {isRetrying ? t('common.loading') : t('common.retry')}
        </button>
      )}
      {canCancel && (
        <button type="button" disabled={isCancelling || notif.status === 'cancelling'} onClick={onCancel} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm disabled:opacity-50">
          <Ban size={16} aria-hidden="true" /> {notif.status === 'cancelling' ? t('notifications.status_cancelling') : t('notifications.cancel')}
        </button>
      )}
      {importing && (
        <button type="button" onClick={() => onNavigate('/servers?openImport=1')} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
          <FolderUp size={16} aria-hidden="true" /> {t('import.btn')}
        </button>
      )}
      {incidentId && pageLink(`/alerts/incidents/${incidentId}`, t('alerts.open_incident'))}
      {imported && pageLink(`/servers/${notif.server_id}`, t('import.notif_open_server'))}
      {crashed && pageLink(`/servers/${notif.server_id}`, t('notifications.crash_open_server'))}
    </div>
  )
}

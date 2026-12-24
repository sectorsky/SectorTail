'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What can be done about an incident: answer a proposal, change its status, act on the server, assign, comment.
 * JA: トラブルに対してできること。提案への返事、状態の変更、サーバーへの操作、担当者の設定、コメントを行う。
 */
import { Archive, Check, MessageSquareWarning, RotateCcw, X, type LucideIcon } from 'lucide-react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'

export type IncidentAction = 'warning' | 'backup' | 'restart'

const NEXT_STATUSES: Record<string, string[]> = {
  open: ['acknowledged', 'in_progress', 'resolved', 'suppressed'],
  acknowledged: ['in_progress', 'resolved', 'suppressed'],
  in_progress: ['resolved', 'suppressed'],
}
const ACTIONS: [IncidentAction, LucideIcon][] = [['warning', MessageSquareWarning], ['backup', Archive], ['restart', RotateCcw]]

interface IncidentTriagePanelProps {
  status: string
  isOpen: boolean
  busy: boolean
  canUpdate: boolean
  canApprove: boolean
  canExecute: boolean
  pendingProposal: 'backup' | 'restart' | null
  assignee: string
  onChangeAssignee: (value: string) => void
  users: { id: string; username: string; display_name?: string }[]
  comment: string
  onChangeComment: (value: string) => void
  onUpdate: (payload: Record<string, unknown>) => Promise<void>
  onProposalDecision: (decision: 'approve' | 'reject', action: string) => Promise<void>
  onSelectExecuteAction: (action: IncidentAction) => void
}

export default function IncidentTriagePanel({
  status, isOpen, busy, canUpdate, canApprove, canExecute, pendingProposal, assignee, onChangeAssignee, users,
  comment, onChangeComment, onUpdate, onProposalDecision, onSelectExecuteAction,
}: IncidentTriagePanelProps) {
  const { t } = useI18n()
  const nextStatuses = NEXT_STATUSES[status] ?? []

  return (
    <div className="space-y-5">
      {canApprove && isOpen && pendingProposal && (
        <SectionCard title={t('alerts.proposal_title')} description={t('alerts.proposal_pending', { action: t(`alerts.execute_${pendingProposal}`) })}>
          <div className="flex flex-wrap gap-2.5">
            <button type="button" disabled={busy} onClick={() => void onProposalDecision('approve', pendingProposal)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
              <Check size={17} aria-hidden="true" /> {t('alerts.proposal_approve_btn')}
            </button>
            <button type="button" disabled={busy} onClick={() => void onProposalDecision('reject', pendingProposal)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
              <X size={17} aria-hidden="true" /> {t('alerts.proposal_reject_btn')}
            </button>
          </div>
        </SectionCard>
      )}

      {canUpdate && (
        <SectionCard title={t('alerts.status_update')} description={nextStatuses.length === 0 ? t('alerts.status_terminal') : undefined}>
          {nextStatuses.length > 0 && (
            <div className="flex flex-wrap gap-2.5">
              {nextStatuses.map((next) => (
                <button key={next} type="button" disabled={busy} onClick={() => void onUpdate({ status: next })} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">
                  {t(`alerts.mark_${next}`)}
                </button>
              ))}
            </div>
          )}
          <Field label={t('alerts.assignee')}>
            <select value={assignee} onChange={(event) => onChangeAssignee(event.target.value)} className={INPUT_CLASS}>
              <option value="">{t('alerts.assignee_none')}</option>
              {users.map((user) => <option key={user.id} value={user.id}>{user.display_name || user.username}</option>)}
            </select>
          </Field>
          <button type="button" disabled={busy} onClick={() => void onUpdate({ assignee_id: assignee || null })} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">
            {t('alerts.assignee_save')}
          </button>
          <Field label={t('alerts.comment')}>
            <textarea rows={3} maxLength={2000} value={comment} onChange={(event) => onChangeComment(event.target.value)} placeholder={t('alerts.comment_placeholder')} className={INPUT_CLASS} />
          </Field>
          <button type="button" disabled={busy || !comment.trim()} onClick={() => void onUpdate({ comment })} className="btn-puffy min-h-11 px-5 text-sm disabled:opacity-50">
            {t('alerts.comment_submit')}
          </button>
        </SectionCard>
      )}

      {canExecute && isOpen && (
        <SectionCard title={t('alerts.execute_action')} description={t('alerts.execute_note')}>
          <div className="flex flex-wrap gap-2.5">
            {ACTIONS.map(([action, Icon]) => (
              <button key={action} type="button" disabled={busy} onClick={() => onSelectExecuteAction(action)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
                <Icon size={17} aria-hidden="true" /> {t(`alerts.execute_${action}`)}
              </button>
            ))}
          </div>
        </SectionCard>
      )}
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Right-rail triage panel for alert incident detail handling approvals, status updates, assignee changes, comments, and actions.
 * JA: アラートインシデント詳細画面において承認判断、ステータス更新、担当者変更、コメント投稿、および自動対処アクションを担う右ペインパネル。
 */

import { CheckCircle2, PlayCircle, XCircle } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

const NEXT_STATUSES: Record<string, string[]> = {
  open: ['acknowledged', 'in_progress', 'resolved', 'suppressed'],
  acknowledged: ['in_progress', 'resolved', 'suppressed'],
  in_progress: ['resolved', 'suppressed'],
  resolved: [],
  suppressed: [],
}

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
  onSelectExecuteAction: (action: 'warning' | 'backup' | 'restart') => void
}

const INPUT_CLS =
  'w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * EN: Renders incident triage controls for proposals, workflow transitions, assignments, comments, and remediations.
 * JA: 承認プロポーザル、ワークフロー更新、担当者設定、コメント、および緊急対処アクションの操作 UI を描画する。
 */
export default function IncidentTriagePanel({
  status,
  isOpen,
  busy,
  canUpdate,
  canApprove,
  canExecute,
  pendingProposal,
  assignee,
  onChangeAssignee,
  users,
  comment,
  onChangeComment,
  onUpdate,
  onProposalDecision,
  onSelectExecuteAction,
}: IncidentTriagePanelProps) {
  const { t } = useI18n()

  return (
    <div className="space-y-6">
      {canApprove && isOpen && pendingProposal && (
        <div className="card-puffy border-2 border-pastel-pink/50 p-6">
          <h2 className="mb-1 font-black text-gray-800 dark:text-white">{t('alerts.proposal_title')}</h2>
          <p className="mb-3 text-xs font-semibold text-gray-500 dark:text-gray-300">
            {t('alerts.proposal_pending', { action: t(`alerts.execute_${pendingProposal}`) })}
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void onProposalDecision('approve', pendingProposal)}
              className="btn-puffy flex items-center gap-1.5 px-4 py-2 text-xs font-black text-gray-800 disabled:opacity-40"
            >
              <CheckCircle2 size={14} />
              {t('alerts.proposal_approve_btn')}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void onProposalDecision('reject', pendingProposal)}
              className="flex items-center gap-1.5 rounded-xl border-2 border-red-200 bg-white px-4 py-2 text-xs font-black text-red-500 hover:bg-red-50 disabled:opacity-40 dark:border-red-900/40 dark:bg-dream-bg dark:text-red-300 dark:hover:bg-red-950/30"
            >
              <XCircle size={14} />
              {t('alerts.proposal_reject_btn')}
            </button>
          </div>
        </div>
      )}

      {canUpdate && (
        <div className="card-puffy space-y-4 p-6">
          <h2 className="font-black text-gray-800 dark:text-white">{t('alerts.status_update')}</h2>
          <div className="flex flex-wrap gap-2">
            {(NEXT_STATUSES[status] || []).map((nextStatus) => (
              <button
                key={nextStatus}
                type="button"
                disabled={busy}
                onClick={() => void onUpdate({ status: nextStatus })}
                className="rounded-xl bg-pastel-blue px-3 py-2 text-xs font-black text-gray-700 shadow-btn disabled:opacity-50"
              >
                {t(`alerts.status_${nextStatus}`)}
              </button>
            ))}
            {(NEXT_STATUSES[status] || []).length === 0 && (
              <p className="text-xs font-semibold text-gray-400">{t('alerts.status_terminal')}</p>
            )}
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-black text-gray-500 dark:text-gray-300">{t('alerts.assignee')}</label>
            <div className="flex flex-col gap-2 sm:flex-row xl:flex-col 2xl:flex-row">
              <select className={INPUT_CLS} value={assignee} onChange={(e) => onChangeAssignee(e.target.value)}>
                <option value="">{t('alerts.assignee_none')}</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.display_name || u.username}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy}
                onClick={() => void onUpdate({ assignee_id: assignee || null })}
                className="shrink-0 whitespace-nowrap rounded-xl border border-pastel-blue/40 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-btn transition hover:bg-pastel-blue/15 disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
              >
                {t('alerts.assignee_save')}
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">{t('alerts.comment')}</label>
            <textarea
              className={INPUT_CLS}
              rows={3}
              maxLength={2000}
              value={comment}
              onChange={(e) => onChangeComment(e.target.value)}
              placeholder={t('alerts.comment_placeholder')}
            />
            <div className="mt-2 flex justify-end">
              <button
                type="button"
                disabled={busy || !comment.trim()}
                onClick={() => void onUpdate({ comment })}
                className="btn-puffy px-4 py-2 text-xs font-black text-gray-800 disabled:opacity-50"
              >
                {t('alerts.comment_submit')}
              </button>
            </div>
          </div>
        </div>
      )}

      {canExecute && isOpen && (
        <div className="card-puffy p-6">
          <h2 className="mb-1 font-black text-gray-800 dark:text-white">{t('alerts.execute_action')}</h2>
          <p className="mb-3 text-xs text-gray-400">{t('alerts.execute_note')}</p>
          <div className="flex flex-wrap gap-2">
            {(['warning', 'backup', 'restart'] as const).map((act) => (
              <button
                key={act}
                type="button"
                disabled={busy}
                onClick={() => onSelectExecuteAction(act)}
                className="flex items-center gap-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-xs font-black text-gray-600 transition hover:bg-pastel-blue/10 disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-surface"
              >
                <PlayCircle size={14} /> {t(`alerts.execute_${act}`)}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

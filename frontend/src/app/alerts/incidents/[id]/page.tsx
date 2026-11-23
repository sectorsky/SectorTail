'use client';

/**
 * EN: Alert incident detail page showing triggering metric snapshots, comments, and resolution actions.
 * JA: トリガー時のメトリクススナップショット、コメント、および解決操作を提供するインシデント詳細ページ。
 */

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import toast from 'react-hot-toast'
import { ArrowLeft, CheckCircle2, PlayCircle, XCircle } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import IncidentTimelineList from '@/components/alerts/IncidentTimelineList'
import { alertApi, userApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage, langToBcp47 } from '@/lib/utils'
import { PERM } from '@/lib/permissions'

const NEXT_STATUSES: Record<string, string[]> = {
  open: ['acknowledged', 'in_progress', 'resolved', 'suppressed'],
  acknowledged: ['in_progress', 'resolved', 'suppressed'],
  in_progress: ['resolved', 'suppressed'],
  resolved: [],
  suppressed: [],
}

export default function AlertIncidentDetailPage() {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const { user, hasPermission } = useAuth()
  const params = useParams()
  const id = String(params?.id || '')
  const locale = langToBcp47(lang)
  const isAdmin = user?.role === 'admin'
  const canUpdate = isAdmin || hasPermission(PERM.ALERT_INCIDENT_UPDATE)
  const canExecute = isAdmin || hasPermission(PERM.ALERT_ACTION_EXECUTE)
  const canApprove = isAdmin || hasPermission(PERM.ALERT_ACTION_APPROVE)

  const [incident, setIncident] = useState<any>(null)
  const [entries, setEntries] = useState<any[]>([])
  const [users, setUsers] = useState<any[]>([])
  const [comment, setComment] = useState('')
  const [assignee, setAssignee] = useState('')
  const [view, setView] = useState<'loading' | 'ready' | 'error'>('loading')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reloadSeq, setReloadSeq] = useState(0)
  const [pendingAction, setPendingAction] = useState<'warning' | 'backup' | 'restart' | null>(null)

  const fmt = (iso: string | null) => {
    if (!iso) return '—'
    try {
      return new Intl.DateTimeFormat(locale, {
        timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
      }).format(new Date(iso))
    } catch { return iso }
  }

  useEffect(() => {
    if (!id) return
    let active = true
    alertApi.getIncident(id).then((res) => {
      if (!active) return
      setIncident(res.data.incident)
      setEntries(res.data.entries || [])
      setAssignee(res.data.incident?.assignee_id || '')
      setView('ready')
    }).catch((e) => {
      if (!active) return
      setView('error')
      setError(extractErrorMessage(e, t('alerts.error_load'), t))
    })
    return () => { active = false }
  }, [id, t, reloadSeq])
  useEffect(() => {
    if (!canUpdate) return
    userApi.list().then(r => setUsers(r.data || [])).catch(() => setUsers([]))
  }, [canUpdate])

  const doUpdate = async (payload: any) => {
    setBusy(true)
    try {
      await alertApi.updateIncident(id, payload)
      toast.success(t('alerts.incident_updated'))
      setComment('')
      setReloadSeq((n) => n + 1)
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    } finally { setBusy(false) }
  }

  const doExecute = async (action: string) => {
    setBusy(true)
    try {
      const res = await alertApi.executeAction(id, action)
      const ok = res.data?.result?.result === 'ok'
      if (ok) toast.success(t('alerts.execute_done'))
      else toast.error(t('alerts.execute_failed', { reason: res.data?.result?.reason || '' }))
      setPendingAction(null)
      setReloadSeq((n) => n + 1)
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.execute_failed', { reason: '' }), t))
    } finally { setBusy(false) }
  }

  const doProposalDecision = async (decision: 'approve' | 'reject', action: string) => {
    setBusy(true)
    try {
      const res = await alertApi.approveAction(id, { decision, action })
      if (decision === 'reject') {
        toast.success(t('alerts.proposal_rejected'))
      } else if (res.data?.result?.result === 'ok') {
        toast.success(t('alerts.proposal_approved'))
      } else {
        toast.error(t('alerts.execute_failed', { reason: res.data?.result?.reason || '' }))
      }
      setReloadSeq((n) => n + 1)
    } catch (e) {
      toast.error(extractErrorMessage(e, t('alerts.save_error'), t))
    } finally { setBusy(false) }
  }

  const pendingProposal = (() => {
    let proposed: string | null = null
    for (const e of entries) {
      if (e.entry_type !== 'action') continue
      const d = e.detail || {}
      if (d.result === 'proposed' || d.proposal_action) {
        const raw = String(d.proposal_action || d.action || '')
        proposed = raw.replace('_proposal', '')
      }
      if (d.decision === 'approved' || d.decision === 'rejected') {
        proposed = null
      }
    }
    return proposed === 'backup' || proposed === 'restart' ? proposed : null
  })()

  if (view === 'loading') {
    return <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')}><LoadingSpinner className="py-12" /></AppLayout>
  }
  if (view === 'error') {
    return <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')}><div className="card-puffy p-6 text-center text-sm font-bold text-red-500" role="alert">{error}</div></AppLayout>
  }

  const inputCls = 'w-full rounded-xl border-2 border-pastel-blue/40 px-3 py-2 text-sm font-semibold dark:bg-dream-surface dark:text-white dark:border-dream-border focus:outline-none'
  const isOpen = ['open', 'acknowledged', 'in_progress'].includes(incident.status)
  const sevTone: Record<string, string> = {
    info: 'bg-pastel-blue/35 text-blue-700 dark:bg-blue-500/20 dark:text-blue-200',
    warning: 'bg-pastel-yellow/55 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200',
    critical: 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200',
  }

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')}>
      <div className="space-y-6">
        <Link href="/alerts/incidents" className="inline-flex items-center gap-1 text-sm font-bold text-gray-500 hover:text-gray-700 dark:text-gray-300">
          <ArrowLeft size={16} /> {t('alerts.title_incidents')}
        </Link>

        <div className="card-puffy p-6">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-lg font-black text-gray-800 dark:text-white">
              {incident.server_name || incident.server_id} — {t(`alerts.metric_${incident.metric}`)}
            </h1>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-black ${sevTone[incident.severity] || sevTone.warning}`}>
              {t(`alerts.severity_${incident.severity}`)}
            </span>
            <span className="text-sm font-black text-gray-500">{t(`alerts.status_${incident.status}`)}</span>
          </div>
          <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.fired_at')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{fmt(incident.fired_at)}</dd></div>
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.resolved_at')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{fmt(incident.resolved_at)}</dd></div>
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.value')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.fire_value ?? '—'}</dd></div>
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.notify_count')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.notify_count}</dd></div>
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.rule_label')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.rule_name || incident.rule_id || '—'}</dd></div>
            <div><dt className="text-xs font-black text-gray-400">{t('alerts.eval_status')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.detail?.eval_status ? t(`alerts.eval_${incident.detail.eval_status}`) : '—'}</dd></div>
          </dl>
          {incident.server_id && (
            <Link href={`/analytics?server=${incident.server_id}`} className="mt-3 inline-block text-sm font-bold text-blue-500 hover:underline">
              {t('alerts.open_analytics')}
            </Link>
          )}
        </div>

        {canUpdate && (
          <div className="card-puffy space-y-4 p-6">
            <h2 className="font-black text-gray-800 dark:text-white">{t('alerts.status_update')}</h2>
            <div className="flex flex-wrap gap-2">
              {(NEXT_STATUSES[incident.status] || []).map(s => (
                <button
                  key={s} disabled={busy}
                  onClick={() => doUpdate({ status: s })}
                  className="rounded-xl bg-pastel-blue px-3 py-2 text-xs font-black text-gray-700 shadow-btn disabled:opacity-50"
                >
                  {t(`alerts.status_${s}`)}
                </button>
              ))}
              {(NEXT_STATUSES[incident.status] || []).length === 0 && (
                <p className="text-xs font-semibold text-gray-400">{t('alerts.status_terminal')}</p>
              )}
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">{t('alerts.assignee')}</label>
                <select className={inputCls} value={assignee} onChange={e => setAssignee(e.target.value)}>
                  <option value="">{t('alerts.assignee_none')}</option>
                  {users.map((u: any) => <option key={u.id} value={u.id}>{u.display_name || u.username}</option>)}
                </select>
              </div>
              <div className="flex items-end">
                <button disabled={busy} onClick={() => doUpdate({ assignee_id: assignee || null })} className="rounded-xl bg-white px-3 py-2 text-xs font-bold text-gray-600 shadow-btn dark:bg-dream-surface dark:text-gray-300 disabled:opacity-50">
                  {t('alerts.assignee_save')}
                </button>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-black text-gray-500 dark:text-gray-300">{t('alerts.comment')}</label>
              <textarea
                className={inputCls} rows={3} maxLength={2000}
                value={comment} onChange={e => setComment(e.target.value)}
                placeholder={t('alerts.comment_placeholder')}
              />
              <div className="mt-2 flex justify-end">
                <button disabled={busy || !comment.trim()} onClick={() => doUpdate({ comment })} className="rounded-xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-800 shadow-btn disabled:opacity-50">
                  {t('alerts.comment_submit')}
                </button>
              </div>
            </div>
          </div>
        )}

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
                onClick={() => doProposalDecision('approve', pendingProposal)}
                className="btn-puffy flex items-center gap-1.5 px-4 py-2 text-xs font-black text-gray-800 disabled:opacity-40"
              >
                <CheckCircle2 size={14} />
                {t('alerts.proposal_approve_btn')}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => doProposalDecision('reject', pendingProposal)}
                className="flex items-center gap-1.5 rounded-xl border-2 border-red-200 bg-white px-4 py-2 text-xs font-black text-red-500 hover:bg-red-50 disabled:opacity-40 dark:border-red-900/40 dark:bg-dream-surface dark:text-red-300"
              >
                <XCircle size={14} />
                {t('alerts.proposal_reject_btn')}
              </button>
            </div>
          </div>
        )}

        {canExecute && isOpen && (
          <div className="card-puffy p-6">
            <h2 className="mb-1 font-black text-gray-800 dark:text-white">{t('alerts.execute_action')}</h2>
            <p className="mb-3 text-xs text-gray-400">{t('alerts.execute_note')}</p>
            <div className="flex flex-wrap gap-2">
              {(['warning', 'backup', 'restart'] as const).map(a => (
                <button
                  key={a} disabled={busy}
                  onClick={() => setPendingAction(a)}
                  className="flex items-center gap-1 rounded-xl border-2 border-pastel-blue/40 px-3 py-2 text-xs font-black text-gray-600 disabled:opacity-50 dark:text-gray-300"
                >
                  <PlayCircle size={14} /> {t(`alerts.execute_${a}`)}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="card-puffy p-6">
          <h2 className="mb-3 font-black text-gray-800 dark:text-white">{t('alerts.timeline')}</h2>
          <IncidentTimelineList entries={entries} formatTimestamp={fmt} />
        </div>
      </div>

      <ConfirmActionModal
        open={Boolean(pendingAction)} tone={pendingAction === 'restart' ? 'danger' : 'warning'}
        title={t('alerts.execute_action')} confirmLabel={pendingAction ? t(`alerts.execute_${pendingAction}`) : t('common.confirm')}
        description={pendingAction ? t('alerts.execute_confirm', { action: t(`alerts.execute_${pendingAction}`) }) : ''}
        loading={busy} onCancel={() => setPendingAction(null)} onConfirm={() => { if (pendingAction) void doExecute(pendingAction) }}
      />
    </AppLayout>
  )
}

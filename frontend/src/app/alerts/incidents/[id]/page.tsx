'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert incident detail page showing triggering metric snapshots, comments, and resolution actions.
 * JA: トリガー時のメトリクススナップショット、コメント、および解決操作を提供するインシデント詳細ページ。
 */

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import toast from 'react-hot-toast'
import { ArrowLeft } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import IncidentTimelineList from '@/components/alerts/IncidentTimelineList'
import IncidentTriagePanel from '@/components/alerts/IncidentTriagePanel'
import { alertApi, userApi } from '@/lib/api'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage, langToBcp47, translateKeySafe } from '@/lib/utils'
import { PERM } from '@/lib/permissions'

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
      if (isReauthCancelled(e)) return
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
      if (isReauthCancelled(e)) return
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
    return <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')} maxWidth="standard"><LoadingSpinner className="py-12" /></AppLayout>
  }
  if (view === 'error') {
    return <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')} maxWidth="standard"><div className="card-puffy p-6 text-center text-sm font-bold text-red-500 dark:text-red-300" role="alert">{error}</div></AppLayout>
  }

  const isOpen = ['open', 'acknowledged', 'in_progress'].includes(incident.status)
  const hasRightRail = canUpdate || (canApprove && isOpen && Boolean(pendingProposal)) || (canExecute && isOpen)
  const sevTone: Record<string, string> = {
    info: 'bg-pastel-blue/35 text-blue-700 dark:bg-blue-500/20 dark:text-blue-200',
    warning: 'bg-pastel-yellow/55 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200',
    critical: 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200',
  }

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.detail_title')} maxWidth="standard">
      <div className="space-y-6">
        <Link href="/alerts/incidents" className="inline-flex items-center gap-1 text-sm font-bold text-gray-500 hover:text-gray-700 dark:text-gray-300 dark:hover:text-white">
          <ArrowLeft size={16} /> {t('alerts.title_incidents')}
        </Link>

        <div className={hasRightRail ? 'grid grid-cols-1 items-start gap-6 xl:grid-cols-12' : 'space-y-6'}>
          <div className={hasRightRail ? 'min-w-0 space-y-6 xl:col-span-8' : 'space-y-6'}>
            <div className="card-puffy p-6">
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-lg font-black text-gray-800 dark:text-white">
                  {incident.server_name || incident.server_id} — {t(`alerts.metric_${incident.metric}`)}
                </h1>
                <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-black ${sevTone[incident.severity] || sevTone.warning}`}>
                  {t(`alerts.severity_${incident.severity}`)}
                </span>
                <span className="text-sm font-black text-gray-500 dark:text-gray-300">{t(`alerts.status_${incident.status}`)}</span>
              </div>
              <dl className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.fired_at')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{fmt(incident.fired_at)}</dd></div>
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.resolved_at')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{fmt(incident.resolved_at)}</dd></div>
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.value')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.fire_value ?? '—'}</dd></div>
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.notify_count')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.notify_count}</dd></div>
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.rule_label')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.rule_name || incident.rule_id || '—'}</dd></div>
                <div><dt className="text-xs font-black text-gray-400">{t('alerts.eval_status')}</dt><dd className="font-semibold text-gray-700 dark:text-gray-200">{incident.detail?.eval_status ? translateKeySafe(t, `alerts.eval_${incident.detail.eval_status}`, String(incident.detail.eval_status)) : '—'}</dd></div>
              </dl>
              {incident.server_id && (
                <Link href={`/analytics?server=${incident.server_id}`} className="mt-3 inline-block text-sm font-bold text-blue-500 hover:underline dark:text-dream-neon-blue">
                  {t('alerts.open_analytics')}
                </Link>
              )}
            </div>

            <div className="card-puffy p-6">
              <h2 className="mb-3 font-black text-gray-800 dark:text-white">{t('alerts.timeline')}</h2>
              <IncidentTimelineList entries={entries} formatTimestamp={fmt} />
            </div>
          </div>

          {hasRightRail && (
            <div className="min-w-0 xl:sticky xl:top-20 xl:col-span-4">
              <IncidentTriagePanel
                status={incident.status}
                isOpen={isOpen}
                busy={busy}
                canUpdate={canUpdate}
                canApprove={canApprove}
                canExecute={canExecute}
                pendingProposal={pendingProposal}
                assignee={assignee}
                onChangeAssignee={setAssignee}
                users={users}
                comment={comment}
                onChangeComment={setComment}
                onUpdate={doUpdate}
                onProposalDecision={doProposalDecision}
                onSelectExecuteAction={setPendingAction}
              />
            </div>
          )}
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

'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One entry of the trouble log: what happened, what has been done, and what can be done now.
 * JA: トラブルの記録 1 件の詳細。起きたこと、これまでの対応、いまできることを表示する。
 */

import { useEffect, useState, type ReactNode } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import toast from 'react-hot-toast'
import { BarChart3 } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { SEVERITY_TONES } from '@/components/alerts/AlertRuleCard'
import IncidentTimelineList from '@/components/alerts/IncidentTimelineList'
import IncidentTriagePanel from '@/components/alerts/IncidentTriagePanel'
import SectionCard from '@/components/ui/SectionCard'
import { resolveAlertUnit } from '@/lib/alertRules'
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

  const frame = { requiredPermission: 'menu.alerts.read', title: t('alerts.detail_title'), back: { href: '/alerts/incidents', label: t('alerts.title_incidents') }, maxWidth: 'standard' } as const
  if (view === 'loading') return <AppLayout {...frame}><LoadingSpinner className="py-12" /></AppLayout>
  if (view === 'error') {
    return <AppLayout {...frame}><p role="alert" className="card-puffy px-6 py-8 text-center text-sm font-bold text-red-600 dark:text-red-300">{error}</p></AppLayout>
  }

  const isOpen = ['open', 'acknowledged', 'in_progress'].includes(incident.status)
  const hasRightRail = canUpdate || (canApprove && isOpen && Boolean(pendingProposal)) || (canExecute && isOpen)
  const facts: [label: string, value: ReactNode][] = [
    [t('alerts.fired_at'), fmt(incident.fired_at)],
    [t('alerts.resolved_at'), incident.resolved_at ? fmt(incident.resolved_at) : t('alerts.still_going')],
    [t('alerts.value'), incident.fire_value != null ? `${incident.fire_value}${resolveAlertUnit(incident.metric, 'ge')}` : '—'],
    [t('alerts.rule_label'), incident.rule_name || incident.rule_id || '—'],
    [t('alerts.notify_count'), incident.notify_count],
    [t('alerts.eval_status'), incident.detail?.eval_status ? translateKeySafe(t, `alerts.eval_${incident.detail.eval_status}`, String(incident.detail.eval_status)) : '—'],
  ]

  return (
    <AppLayout {...frame}>
      <div className={hasRightRail ? 'grid grid-cols-1 items-start gap-5 xl:grid-cols-12' : 'space-y-5'}>
        <div className={hasRightRail ? 'min-w-0 space-y-5 xl:col-span-7' : 'space-y-5'}>
          <section className="card-puffy space-y-4 p-5 sm:p-6">
            <div>
              <h2 className="flex flex-wrap items-center gap-2.5 text-xl font-extrabold text-gray-800 dark:text-white">
                <span className="min-w-0 break-words">{incident.server_name || incident.server_id}: {t(`alerts.metric_${incident.metric}`)}</span>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${SEVERITY_TONES[incident.severity] ?? SEVERITY_TONES.warning}`}>{t(`alerts.severity_${incident.severity}`)}</span>
              </h2>
              <p className="mt-1 text-base font-bold text-gray-700 dark:text-gray-200">{t(`alerts.status_${incident.status}`)}</p>
            </div>
            <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
              {facts.map(([label, value]) => (
                <div key={label}>
                  <dt className="text-xs font-bold text-gray-600 dark:text-gray-300">{label}</dt>
                  <dd className="break-words text-sm font-medium text-gray-800 dark:text-white">{value}</dd>
                </div>
              ))}
            </dl>
            {incident.server_id && (
              <Link href={`/analytics?server=${incident.server_id}`} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                <BarChart3 size={17} aria-hidden="true" /> {t('alerts.open_analytics')}
              </Link>
            )}
          </section>

          <SectionCard title={t('alerts.timeline')}>
            <IncidentTimelineList entries={entries} users={users} formatTimestamp={fmt} />
          </SectionCard>
        </div>

        {hasRightRail && (
          <div className="min-w-0 xl:col-span-5">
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

      <ConfirmActionModal
        open={Boolean(pendingAction)} tone={pendingAction === 'restart' ? 'danger' : 'warning'}
        title={t('alerts.execute_action')} confirmLabel={pendingAction ? t(`alerts.execute_${pendingAction}`) : t('common.confirm')}
        description={pendingAction ? t('alerts.execute_confirm', { action: t(`alerts.execute_${pendingAction}`) }) : ''}
        loading={busy} onCancel={() => setPendingAction(null)} onConfirm={() => { if (pendingAction) void doExecute(pendingAction) }}
      />
    </AppLayout>
  )
}

'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Trouble log: everything that matched a notification rule, newest first.
 * JA: トラブルの記録。通知ルールに当てはまった出来事を、新しい順に表示する。
 */

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { ChevronLeft, ChevronRight, SlidersHorizontal } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import NoticeTabs from '@/components/layout/NoticeTabs'
import { SEVERITY_TONES } from '@/components/alerts/AlertRuleCard'
import EmptyState from '@/components/ui/EmptyState'
import { INPUT_CLASS } from '@/components/ui/Field'
import PageIntro from '@/components/ui/PageIntro'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { ALERT_METRICS, ALERT_SEVERITIES, resolveAlertUnit } from '@/lib/alertRules'
import { alertApi, serverApi } from '@/lib/api'
import { extractErrorMessage, langToBcp47 } from '@/lib/utils'

const STATUSES = ['', 'open', 'acknowledged', 'in_progress', 'resolved', 'suppressed'] as const
const PAGE_SIZE = 25
const STATUS_TONES: Record<string, string> = {
  open: 'text-red-600 dark:text-red-300',
  acknowledged: 'text-amber-700 dark:text-dream-neon-yellow',
  in_progress: 'text-blue-700 dark:text-dream-neon-blue',
  resolved: 'text-green-700 dark:text-green-300',
  suppressed: 'text-gray-600 dark:text-gray-300',
}

export default function AlertIncidentsPage() {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [status, setStatus] = useState<string>('')
  const [severity, setSeverity] = useState<string>('')
  const [metric, setMetric] = useState<string>('')
  const [serverId, setServerId] = useState<string>('')
  const [offset, setOffset] = useState(0)
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [items, setItems] = useState<any[]>([])
  const [total, setTotal] = useState(0)
  const [view, setView] = useState<'loading' | 'ready' | 'empty' | 'error'>('loading')
  const [error, setError] = useState('')
  const [filtersOpen, setFiltersOpen] = useState(false)

  useEffect(() => {
    serverApi.list().then((r) => setServers(Array.isArray(r.data) ? r.data : [])).catch(() => {})
  }, [])

  const fmt = (iso: string | null) => {
    if (!iso) return '—'
    try {
      return new Intl.DateTimeFormat(locale, {
        timeZone: timezone, month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit',
      }).format(new Date(iso))
    } catch { return iso }
  }

  const load = useCallback(async () => {
    setView('loading')
    try {
      const params: Record<string, any> = { limit: PAGE_SIZE, offset }
      if (status) params.status = status
      if (severity) params.severity = severity
      if (metric) params.metric = metric
      if (serverId) params.server_id = serverId
      const res = await alertApi.listIncidents(params)
      const list = res.data.incidents || []
      const headerTotal = Number(res.headers?.['x-total-count'])
      const resolvedTotal = Number.isFinite(headerTotal) && headerTotal >= 0 ? headerTotal : (res.data.total || 0)
      setItems(list)
      setTotal(resolvedTotal)
      setView(list.length === 0 ? 'empty' : 'ready')
    } catch (e) {
      setView('error')
      setError(extractErrorMessage(e, t('alerts.error_load'), t))
    }
  }, [status, severity, metric, serverId, offset, t])

  useEffect(() => { void load() }, [load])

  const filterCount = [severity, metric, serverId].filter(Boolean).length
  const changeFilter = (apply: () => void) => { apply(); setOffset(0) }

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_incidents')} maxWidth="narrow">
      <div className="space-y-5">
        <NoticeTabs active="incidents" />
        <PageIntro description={t('alerts.incidents_description')} />

        <div className="space-y-3">
          <div className="flex gap-2.5">
            <select value={status} onChange={(event) => changeFilter(() => setStatus(event.target.value))} aria-label={t('alerts.status_filter')} className={`${INPUT_CLASS} min-w-0 flex-1`}>
              {STATUSES.map((item) => <option key={item || 'all'} value={item}>{item ? t(`alerts.status_${item}`) : t('alerts.all_statuses')}</option>)}
            </select>
            <button type="button" aria-expanded={filtersOpen} onClick={() => setFiltersOpen((open) => !open)} className="btn-plain inline-flex min-h-11 shrink-0 items-center gap-2 px-4 text-sm">
              <SlidersHorizontal size={17} aria-hidden="true" />
              {t('notifications.filters')}{filterCount > 0 && ` (${filterCount})`}
            </button>
          </div>
          {filtersOpen && (
            <div className="grid gap-2.5 sm:grid-cols-3">
              <select value={severity} onChange={(event) => changeFilter(() => setSeverity(event.target.value))} aria-label={t('alerts.severity')} className={INPUT_CLASS}>
                <option value="">{t('alerts.all_severities')}</option>
                {ALERT_SEVERITIES.map((item) => <option key={item} value={item}>{t(`alerts.severity_${item}`)}</option>)}
              </select>
              <select value={metric} onChange={(event) => changeFilter(() => setMetric(event.target.value))} aria-label={t('alerts.metric')} className={INPUT_CLASS}>
                <option value="">{t('alerts.all_metrics')}</option>
                {ALERT_METRICS.map((item) => <option key={item} value={item}>{t(`alerts.metric_${item}`)}</option>)}
              </select>
              <select value={serverId} onChange={(event) => changeFilter(() => setServerId(event.target.value))} aria-label={t('alerts.server')} className={INPUT_CLASS}>
                <option value="">{t('alerts.server_all')}</option>
                {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
              </select>
            </div>
          )}
        </div>

        {view === 'loading' && items.length === 0 && <LoadingSpinner className="py-12" />}
        {view === 'error' && <p role="alert" className="card-puffy px-6 py-8 text-center text-sm font-bold text-red-600 dark:text-red-300">{error}</p>}
        {view === 'empty' && (
          status || filterCount > 0
            ? <p className="card-puffy px-6 py-12 text-center text-sm text-gray-600 dark:text-gray-300">{t('alerts.no_match')}</p>
            : <EmptyState pose="wave" title={t('alerts.empty_incidents')} description={t('alerts.empty_incidents_desc')} />
        )}
        {(view === 'ready' || view === 'loading') && items.length > 0 && (
          <ul className="card-puffy divide-y divide-pastel-blue/25 overflow-hidden dark:divide-dream-border">
            {items.map((incident) => (
              <li key={incident.id}>
                <Link href={`/alerts/incidents/${incident.id}`} className="flex items-center gap-3 px-4 py-4 transition-colors hover:bg-pastel-blue/10 dark:hover:bg-dream-bg/50 sm:px-5">
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="flex flex-wrap items-center gap-2 text-base font-bold text-gray-800 dark:text-white">
                      <span className="min-w-0 break-words">{incident.server_name || incident.server_id}: {t(`alerts.metric_${incident.metric}`)}</span>
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${SEVERITY_TONES[incident.severity] ?? SEVERITY_TONES.warning}`}>{t(`alerts.severity_${incident.severity}`)}</span>
                    </p>
                    <p className="text-sm text-gray-600 dark:text-gray-300">
                      {[
                        t('alerts.started_at', { time: fmt(incident.fired_at) }),
                        incident.resolved_at && t('alerts.ended_at', { time: fmt(incident.resolved_at) }),
                        incident.fire_value != null && t('alerts.value_was', { value: `${incident.fire_value}${resolveAlertUnit(incident.metric, 'ge')}` }),
                      ].filter(Boolean).join(' ・ ')}
                    </p>
                  </div>
                  <span className={`shrink-0 text-sm font-bold ${STATUS_TONES[incident.status] ?? ''}`}>{t(`alerts.status_${incident.status}`)}</span>
                  <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-400" />
                </Link>
              </li>
            ))}
          </ul>
        )}
        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between gap-3 text-sm font-bold text-gray-600 dark:text-gray-300">
            <span className="tabular-nums">{offset + 1}–{Math.min(offset + items.length, total)} / {total}</span>
            <div className="flex gap-2">
              <button type="button" disabled={offset === 0} onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))} className="btn-plain inline-flex min-h-10 items-center gap-1 px-4 text-sm disabled:opacity-40">
                <ChevronLeft size={16} aria-hidden="true" /> {t('common.prev')}
              </button>
              <button type="button" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset((value) => value + PAGE_SIZE)} className="btn-plain inline-flex min-h-10 items-center gap-1 px-4 text-sm disabled:opacity-40">
                {t('common.next')} <ChevronRight size={16} aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  )
}

'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert incidents history page displaying fired alert states, multi-axis filters, pagination, and severity badges.
 * JA: 発火したアラート状態、多軸フィルタ、ページング、および重要度バッジを表示するインシデント履歴ページ。
 */

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { AlertTriangle, BellRing, ChevronLeft, ChevronRight } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { alertApi, serverApi } from '@/lib/api'
import { extractErrorMessage, langToBcp47 } from '@/lib/utils'

const STATUSES = ['', 'open', 'acknowledged', 'in_progress', 'resolved', 'suppressed'] as const
const SEVERITIES = ['', 'info', 'warning', 'critical'] as const
const METRICS = ['', 'cpu_percent', 'memory_mb', 'tps', 'mspt', 'player_count', 'disk_free_mb', 'uptime_percent', 'collection_delay_ms', 'missing_rate_percent'] as const
const PAGE_SIZE = 25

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

  useEffect(() => {
    serverApi.list().then((r) => setServers(Array.isArray(r.data) ? r.data : [])).catch(() => {})
  }, [])

  const fmt = (iso: string | null) => {
    if (!iso) return '—'
    try {
      return new Intl.DateTimeFormat(locale, {
        timeZone: timezone, month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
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

  const sevColor: Record<string, string> = {
    info: 'bg-pastel-blue/35 text-blue-700 dark:bg-blue-500/20 dark:text-blue-200',
    warning: 'bg-pastel-yellow/55 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200',
    critical: 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200',
  }
  const statusColor: Record<string, string> = {
    open: 'text-red-500 dark:text-rose-300',
    acknowledged: 'text-amber-500 dark:text-amber-300',
    in_progress: 'text-blue-500 dark:text-sky-300',
    resolved: 'text-green-600 dark:text-emerald-300',
    suppressed: 'text-gray-400',
  }
  const selectCls =
    'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-bold text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-bg dark:text-white'

  return (
    <AppLayout requiredPermission="menu.alerts.read" title={t('alerts.title_incidents')} maxWidth="standard">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <AlertTriangle size={22} /> {t('alerts.title_incidents')}
            <span className="text-sm font-bold text-gray-400">({total})</span>
          </h1>
          <Link href="/alerts" className="ml-auto flex items-center gap-1 rounded-xl bg-white px-3 py-2 text-sm font-bold text-gray-600 shadow-btn dark:bg-dream-surface dark:text-gray-300">
            <BellRing size={16} /> {t('alerts.title_rules')}
          </Link>
        </div>

        <div className="card-puffy flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap gap-1.5" role="group" aria-label={t('alerts.status_filter')}>
            {STATUSES.map((s) => (
              <button
                key={s || 'all'}
                type="button"
                onClick={() => { setStatus(s); setOffset(0) }}
                aria-pressed={status === s}
                className={`rounded-full px-3 py-1.5 text-xs font-bold transition ${
                  status === s
                    ? 'bg-pastel-blue text-gray-800 shadow-sm dark:bg-dream-neon-blue dark:text-gray-900'
                    : 'border border-pastel-blue/30 bg-white text-gray-500 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300'
                }`}
              >
                {s === '' ? t('alerts.all_statuses') : t(`alerts.status_${s}`)}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2 lg:shrink-0">
            <select aria-label={t('alerts.all_severities')} value={severity} onChange={(e) => { setSeverity(e.target.value); setOffset(0) }} className={selectCls}>
              {SEVERITIES.map((sv) => (
                <option key={sv || 'all'} value={sv}>{sv === '' ? t('alerts.all_severities') : t(`alerts.severity_${sv}`)}</option>
              ))}
            </select>
            <select aria-label={t('alerts.all_metrics')} value={metric} onChange={(e) => { setMetric(e.target.value); setOffset(0) }} className={selectCls}>
              {METRICS.map((mt) => (
                <option key={mt || 'all'} value={mt}>{mt === '' ? t('alerts.all_metrics') : t(`alerts.metric_${mt}`)}</option>
              ))}
            </select>
            <select aria-label={t('alerts.server_all')} value={serverId} onChange={(e) => { setServerId(e.target.value); setOffset(0) }} className={selectCls}>
              <option value="">{t('alerts.server_all')}</option>
              {servers.map((srv) => (
                <option key={srv.id} value={srv.id}>{srv.display_name || srv.name}</option>
              ))}
            </select>
          </div>
        </div>

        {view === 'loading' && <LoadingSpinner className="py-10" />}
        {view === 'error' && <div className="card-puffy p-6 text-center text-sm font-bold text-red-500 dark:text-red-300" role="alert">{error}</div>}
        {view === 'empty' && (
          <div className="card-puffy p-10 text-center">
            <p className="font-black text-gray-500 dark:text-gray-300">{t('alerts.empty_incidents')}</p>
            <p className="mt-1 text-sm text-gray-400">{t('alerts.empty_incidents_desc')}</p>
          </div>
        )}
        {view === 'ready' && (
          <div className="space-y-3">
            {items.map((inc) => (
              <Link key={inc.id} href={`/alerts/incidents/${inc.id}`} className="card-puffy grid grid-cols-1 gap-2 p-4 transition-shadow hover:shadow-lg lg:grid-cols-12 lg:items-center lg:gap-3">
                <div className="flex items-center justify-between lg:col-span-2">
                  <span className={`inline-flex w-fit rounded-full px-2.5 py-0.5 text-[11px] font-black ${sevColor[inc.severity] || sevColor.warning}`}>
                    {t(`alerts.severity_${inc.severity}`)}
                  </span>
                  <span className={`text-xs font-black lg:hidden ${statusColor[inc.status] || ''}`}>
                    {t(`alerts.status_${inc.status}`)}
                  </span>
                </div>
                <div className="min-w-0 lg:col-span-4">
                  <p className="truncate font-black text-gray-800 dark:text-white">
                    {inc.server_name || inc.server_id} — {t(`alerts.metric_${inc.metric}`)}
                  </p>
                  <p className="text-xs font-semibold text-gray-400 lg:hidden">
                    {t('alerts.fired_at')}: {fmt(inc.fired_at)}
                    {inc.resolved_at && ` / ${t('alerts.resolved_at')}: ${fmt(inc.resolved_at)}`}
                    {inc.fire_value != null && ` / ${t('alerts.value')}: ${inc.fire_value}`}
                  </p>
                </div>
                <div className="hidden text-xs font-bold text-gray-600 dark:text-gray-300 lg:col-span-1 lg:block" title={t('alerts.value')}>
                  {inc.fire_value != null ? inc.fire_value : '—'}
                </div>
                <div className="hidden flex-col text-xs font-semibold text-gray-500 dark:text-gray-400 lg:col-span-3 lg:flex">
                  <span className="truncate">{t('alerts.fired_at')}: {fmt(inc.fired_at)}</span>
                  {inc.resolved_at && <span className="truncate">{t('alerts.resolved_at')}: {fmt(inc.resolved_at)}</span>}
                </div>
                <span className={`hidden text-right text-xs font-black lg:col-span-2 lg:block ${statusColor[inc.status] || ''}`}>
                  {t(`alerts.status_${inc.status}`)}
                </span>
              </Link>
            ))}

            {total > PAGE_SIZE && (
              <div className="flex items-center justify-between pt-2 text-xs font-bold text-gray-500 dark:text-gray-400">
                <span>
                  {offset + 1}–{Math.min(offset + items.length, total)} / {total}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                    className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-3 py-1.5 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
                  >
                    <ChevronLeft size={14} /> {t('common.prev')}
                  </button>
                  <button
                    type="button"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset((o) => o + PAGE_SIZE)}
                    className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-3 py-1.5 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
                  >
                    {t('common.next')} <ChevronRight size={14} />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </AppLayout>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Export panel downloading metrics data in CSV, JSON, Excel, and PDF with selectable telemetry columns.
 * JA: 出力列（fields）のカスタマイズに対応した CSV・JSON・Excel・PDF 形式のメトリクスエクスポートパネル。
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { metricsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'

type ExportFormat = 'csv' | 'json' | 'xlsx' | 'pdf'
type ExportState = 'idle' | 'downloading' | 'done' | 'error' | 'forbidden' | 'rate_limited' | 'expired'

const ALL_EXPORT_FIELDS = [
  'cpu_percent',
  'memory_mb',
  'player_count',
  'tps',
  'mspt',
  'tick_lag_ms',
  'host_cpu_percent',
  'host_memory_percent',
  'disk_used_percent',
  'disk_free_mb',
  'disk_read_kbps',
  'disk_write_kbps',
  'net_sent_kbps',
  'net_recv_kbps',
  'io_wait_percent',
  'entity_count',
  'world_size_mb',
] as const

const ESSENTIAL_FIELDS = ['cpu_percent', 'memory_mb', 'player_count', 'tps', 'mspt'] as const

export default function ExportPanel({
  serverId,
  rangeParams,
  timezone,
}: {
  serverId: string
  rangeParams: Record<string, string | number>
  timezone: string
}) {
  const { t, lang } = useI18n()
  const [format, setFormat] = useState<ExportFormat>('csv')
  const [granularity, setGranularity] = useState<'raw' | '5m' | '1h' | '1d'>('raw')
  const [agg, setAgg] = useState<'raw' | 'mean'>('raw')
  const [reportKind, setReportKind] = useState<'daily' | 'weekly'>('daily')
  const [selectedFields, setSelectedFields] = useState<string[]>([...ALL_EXPORT_FIELDS])
  const [showFields, setShowFields] = useState(false)
  const [state, setState] = useState<ExportState>('idle')
  const [message, setMessage] = useState('')

  const stateText: Record<ExportState, string> = {
    idle: '',
    downloading: t('analytics.export_state_downloading'),
    done: t('analytics.export_state_done'),
    error: t('analytics.export_state_error'),
    forbidden: t('analytics.export_state_forbidden'),
    rate_limited: t('analytics.export_state_rate_limited'),
    expired: t('analytics.export_state_expired'),
  }

  const toggleField = (field: string) => {
    setSelectedFields((prev) =>
      prev.includes(field) ? prev.filter((f) => f !== field) : [...prev, field],
    )
  }

  async function run() {
    setState('downloading')
    setMessage('')
    try {
      let res: any
      const langCode = lang.split('_')[0]
      if (format === 'pdf') {
        res = await metricsApi.reportPdf(serverId, { kind: reportKind, lang: langCode, tz: timezone })
      } else {
        const params: Record<string, string | number> = {
          ...rangeParams,
          format,
          granularity: format === 'xlsx' ? 'raw' : granularity,
          agg,
          tz: timezone,
          lang: langCode,
        }
        if (selectedFields.length > 0 && selectedFields.length < ALL_EXPORT_FIELDS.length) {
          params.fields = selectedFields.join(',')
        }
        res = await metricsApi.exportFile(serverId, params)
      }

      const cd: string = res.headers?.['content-disposition'] || ''
      const m = /filename="?([^";]+)"?/.exec(cd)
      const defaultExt = format === 'xlsx' ? 'xlsx' : format === 'pdf' ? 'pdf' : format
      const name = m?.[1] || `metrics_${serverId}.${defaultExt}`
      const url = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = name
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
      setState('done')
    } catch (e: any) {
      const status = e?.response?.status
      if (status === 403) setState('forbidden')
      else if (status === 429) setState('rate_limited')
      else if (status === 401) setState('expired')
      else {
        setState('error')
        setMessage(typeof e?.message === 'string' ? e.message : '')
      }
    }
  }

  return (
    <div className="card-puffy min-w-0 p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.export_title')}</h3>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <label className="text-xs font-semibold text-gray-500 dark:text-gray-400">{t('analytics.export_format')}</label>
        <select
          value={format}
          onChange={(e) => setFormat(e.target.value as ExportFormat)}
          className="px-2 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white text-xs font-bold"
        >
          <option value="csv">CSV</option>
          <option value="json">JSON</option>
          <option value="xlsx">{t('analytics.export_format_xlsx')}</option>
          <option value="pdf">{t('analytics.export_format_pdf')}</option>
        </select>

        {format === 'pdf' ? (
          <>
            <label className="text-xs font-semibold text-gray-500 dark:text-gray-400">{t('analytics.report_title')}</label>
            <select
              value={reportKind}
              onChange={(e) => setReportKind(e.target.value as 'daily' | 'weekly')}
              className="px-2 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white text-xs font-bold"
            >
              <option value="daily">{t('analytics.report_daily')}</option>
              <option value="weekly">{t('analytics.report_weekly')}</option>
            </select>
          </>
        ) : format === 'xlsx' ? (
          <span className="text-[11px] text-gray-500 dark:text-gray-400 font-medium">
            ({t('export.sheet_summary')} / {t('export.sheet_raw')} / {t('export.sheet_incidents')} / {t('export.sheet_events')})
          </span>
        ) : (
          <>
            <label className="text-xs font-semibold text-gray-500 dark:text-gray-400">{t('analytics.export_granularity')}</label>
            <select
              value={granularity}
              onChange={(e) => setGranularity(e.target.value as any)}
              className="px-2 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white text-xs font-bold"
            >
              <option value="raw">{t('analytics.granularity_raw')}</option>
              <option value="5m">{t('analytics.granularity_5m')}</option>
              <option value="1h">{t('analytics.granularity_1h')}</option>
              <option value="1d">{t('analytics.granularity_1d')}</option>
            </select>
            <select
              value={agg}
              onChange={(e) => setAgg(e.target.value as 'raw' | 'mean')}
              className="px-2 py-1.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white text-xs font-bold"
            >
              <option value="raw">raw</option>
              <option value="mean">mean</option>
            </select>
          </>
        )}

        <button
          type="button"
          onClick={() => void run()}
          disabled={state === 'downloading' || (format !== 'pdf' && selectedFields.length === 0)}
          className="px-4 py-1.5 rounded-xl bg-pastel-blue text-gray-700 dark:text-gray-900 text-xs font-bold shadow-btn hover:opacity-95 disabled:opacity-50 flex items-center gap-1.5 transition-all"
        >
          {t('analytics.export_download')}
        </button>
      </div>

      {format !== 'pdf' && (
        <div className="rounded-xl border border-pastel-blue/30 dark:border-dream-border/60 bg-white/50 dark:bg-dream-bg/40 p-2.5">
          <button
            type="button"
            onClick={() => setShowFields((v) => !v)}
            className="flex w-full items-center justify-between text-xs font-bold text-gray-600 dark:text-gray-300"
          >
            <span>{t('analytics.export_fields_toggle', { count: selectedFields.length, total: ALL_EXPORT_FIELDS.length })}</span>
            {showFields ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
          {showFields && (
            <div className="mt-2.5 space-y-2">
              <div className="flex flex-wrap gap-2 text-[11px]">
                <button type="button" onClick={() => setSelectedFields([...ALL_EXPORT_FIELDS])} className="px-2 py-0.5 rounded-lg bg-pastel-blue/30 font-bold text-gray-700 dark:text-white">
                  {t('common.select_all')}
                </button>
                <button type="button" onClick={() => setSelectedFields([...ESSENTIAL_FIELDS])} className="px-2 py-0.5 rounded-lg bg-pastel-purple/30 font-bold text-gray-700 dark:text-white">
                  {t('analytics.export_fields_essential')}
                </button>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5 text-[11px]">
                {ALL_EXPORT_FIELDS.map((field) => {
                  const labelKey = `analytics.hm_field_${field}`
                  const lbl = t(labelKey)
                  return (
                    <label key={field} className="flex items-center gap-1.5 text-gray-600 dark:text-gray-300 cursor-pointer truncate">
                      <input
                        type="checkbox"
                        checked={selectedFields.includes(field)}
                        onChange={() => toggleField(field)}
                        className="rounded accent-pastel-blue"
                      />
                      <span className="truncate">{lbl !== labelKey ? lbl : field}</span>
                    </label>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {state !== 'idle' && (
        <div role="status" aria-live="polite" className="flex items-center gap-2 pt-1">
          {state === 'downloading' && <LoadingSpinner hideText className="py-0 inline-block" />}
          <p className={`text-xs font-semibold ${state === 'done' ? 'text-green-600 dark:text-dream-neon-green' : state === 'downloading' ? 'text-gray-500 dark:text-gray-400' : 'text-red-500 dark:text-dream-neon-pink'}`}>
            {stateText[state]}
            {message ? ` (${message})` : ''}
          </p>
        </div>
      )}
    </div>
  )
}

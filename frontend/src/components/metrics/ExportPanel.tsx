'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saves the chosen period as a file for a spreadsheet, a script, or a printed report.
 * JA: 選んだ期間の記録を、表計算ソフト・プログラム・印刷用のファイルとして保存する。
 */
import { useState } from 'react'
import { Download } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { metricsApi } from '@/lib/api'
import { translateKeySafe } from '@/lib/utils'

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

  const tabular = format === 'csv' || format === 'json'

  return (
    <SectionCard title={t('analytics.export_title')} description={t('analytics.export_desc')}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('analytics.export_format')} hint={format === 'xlsx' ? t('analytics.export_sheets', { sheets: ['summary', 'raw', 'incidents', 'events'].map((sheet) => t(`export.sheet_${sheet}`)).join(t('ui.list_separator')) }) : undefined}>
          <select value={format} onChange={(event) => setFormat(event.target.value as ExportFormat)} className={INPUT_CLASS}>
            <option value="csv">CSV</option>
            <option value="xlsx">{t('analytics.export_format_xlsx')}</option>
            <option value="json">JSON</option>
            <option value="pdf">{t('analytics.export_format_pdf')}</option>
          </select>
        </Field>
        {format === 'pdf' && (
          <Field label={t('analytics.report_title')}>
            <select value={reportKind} onChange={(event) => setReportKind(event.target.value as 'daily' | 'weekly')} className={INPUT_CLASS}>
              <option value="daily">{t('analytics.report_daily')}</option>
              <option value="weekly">{t('analytics.report_weekly')}</option>
            </select>
          </Field>
        )}
        {tabular && (
          <Field label={t('analytics.export_granularity')}>
            <select value={granularity} onChange={(event) => setGranularity(event.target.value as 'raw' | '5m' | '1h' | '1d')} className={INPUT_CLASS}>
              {(['raw', '5m', '1h', '1d'] as const).map((step) => <option key={step} value={step}>{t(`analytics.granularity_${step}`)}</option>)}
            </select>
          </Field>
        )}
      </div>
      {format !== 'pdf' && (
        <AdvancedSection title={t('analytics.export_fields_toggle', { count: selectedFields.length, total: ALL_EXPORT_FIELDS.length })} contents={[]}>
          {tabular && (
            <Field label={t('analytics.export_agg')}>
              <select value={agg} onChange={(event) => setAgg(event.target.value as 'raw' | 'mean')} className={INPUT_CLASS}>
                <option value="raw">{t('analytics.export_agg_raw')}</option>
                <option value="mean">{t('analytics.export_agg_mean')}</option>
              </select>
            </Field>
          )}
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setSelectedFields([...ALL_EXPORT_FIELDS])} className="btn-plain min-h-9 px-3.5 text-xs">{t('common.select_all')}</button>
            <button type="button" onClick={() => setSelectedFields([...ESSENTIAL_FIELDS])} className="btn-plain min-h-9 px-3.5 text-xs">{t('analytics.export_fields_essential')}</button>
          </div>
          <div className="grid gap-x-5 gap-y-1 sm:grid-cols-2">
            {ALL_EXPORT_FIELDS.map((field) => (
              <label key={field} className="flex min-h-9 cursor-pointer items-center gap-2.5 text-sm text-gray-700 dark:text-gray-200">
                <input type="checkbox" checked={selectedFields.includes(field)} onChange={() => toggleField(field)} className="h-5 w-5 shrink-0 accent-blue-500" />
                <span className="min-w-0">{translateKeySafe(t, `analytics.hm_field_${field}`, translateKeySafe(t, `export.col.${field}`, field))}</span>
              </label>
            ))}
          </div>
        </AdvancedSection>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" onClick={() => void run()} disabled={state === 'downloading' || (format !== 'pdf' && selectedFields.length === 0)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-6 text-sm disabled:opacity-50">
          {state === 'downloading' ? <LoadingSpinner size="sm" hideText className="py-0" /> : <Download size={17} aria-hidden="true" />}
          {t('analytics.export_download')}
        </button>
        {state !== 'idle' && (
          <p role="status" className={state === 'done' ? 'text-sm font-bold text-green-700 dark:text-green-300' : state === 'downloading' ? 'text-sm text-gray-600 dark:text-gray-300' : 'text-sm font-bold text-red-600 dark:text-red-300'}>
            {stateText[state]}{message ? ` (${message})` : ''}
          </p>
        )}
      </div>
    </SectionCard>
  )
}

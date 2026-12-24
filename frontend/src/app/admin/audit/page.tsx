'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Record of who did what and when.
 * JA: だれが、いつ、何をしたかの記録。
 */
import { useState, type FormEvent } from 'react'
import { ChevronLeft, ChevronRight, Download, RefreshCw, Search, SlidersHorizontal } from 'lucide-react'
import AuditDetailDrawer from '@/components/admin/AuditDetailDrawer'
import { AuditActionIcon } from '@/components/icons/semanticIcons'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import ActionMenu from '@/components/ui/ActionMenu'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import PageIntro from '@/components/ui/PageIntro'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { type AuditLogItem, useAuditLogs } from '@/hooks/useAuditLogs'
import { cn, translateKeySafe } from '@/lib/utils'

const PAGE_SIZES = [25, 50, 100, 200]

export default function AuditPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const audit = useAuditLogs(t)
  const { logs, total, loading, filters, updateFilter, page, totalPages } = audit
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [selected, setSelected] = useState<AuditLogItem | null>(null)
  const extraFilters = [filters.actor, filters.ip, filters.detailQuery, filters.dateFrom, filters.dateTo].filter(Boolean).length
  const labelOf = (action: string) => translateKeySafe(t, `audit.actions.${action.replace(/\./g, '_')}`, action)
  const input = (key: 'actor' | 'ip' | 'detailQuery' | 'dateFrom' | 'dateTo', type = 'text') => (
    <input type={type} value={filters[key]} onChange={(event) => updateFilter(key, event.target.value)} className={INPUT_CLASS} />
  )

  return (
    <AppLayout requiredPermission="menu.audit.read" title={t('audit.title')} maxWidth="form">
      <div className="space-y-5">
        <PageIntro
          description={t('audit.page_description')}
          actions={(
            <>
              <button type="button" onClick={audit.refresh} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                <RefreshCw size={16} aria-hidden="true" className={loading ? 'animate-spin' : undefined} /> {t('common.refresh')}
              </button>
              <ActionMenu
                label={t(audit.exporting ? 'audit.exporting' : 'audit.export')}
                showLabel
                items={(['csv', 'json'] as const).map((format) => ({
                  key: format, label: t(`audit.export_${format}`), icon: Download, disabled: audit.exporting !== null || total === 0, onSelect: () => void audit.exportLogs(format),
                }))}
              />
            </>
          )}
        />

        <form
          className="space-y-3"
          onSubmit={(event: FormEvent) => {
            event.preventDefault()
            audit.applySearch()
          }}
        >
          <div className="flex flex-wrap gap-2.5">
            <div className="relative min-w-0 flex-1 basis-60">
              <Search size={18} aria-hidden="true" className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
              <input type="search" value={filters.keyword} onChange={(event) => updateFilter('keyword', event.target.value)} aria-label={t('audit.search')} placeholder={t('audit.search')} className={cn(INPUT_CLASS, 'pl-11')} />
            </div>
            <select value={filters.action} onChange={(event) => updateFilter('action', event.target.value)} aria-label={t('audit.action_filter.label')} className={cn(INPUT_CLASS, 'min-w-0 flex-1 basis-44 sm:max-w-60')}>
              <option value="">{t('audit.action_filter.all')}</option>
              {audit.actions.map((action) => <option key={action} value={action}>{labelOf(action)}</option>)}
            </select>
            <button type="button" aria-expanded={filtersOpen} aria-label={t('audit.advanced_filters')} onClick={() => setFiltersOpen((open) => !open)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              <SlidersHorizontal size={17} aria-hidden="true" />
              {extraFilters > 0 && <span className="rounded-full bg-pastel-pink px-2 text-xs font-black leading-5 text-ink">{extraFilters}</span>}
            </button>
            <button type="submit" className="btn-puffy min-h-11 px-5 text-sm">{t('common.search')}</button>
          </div>
          {filtersOpen && (
            <div className="grid gap-4 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60 sm:grid-cols-2 lg:grid-cols-3">
              <Field label={t('audit.filter_date_from')}>{input('dateFrom', 'date')}</Field>
              <Field label={t('audit.filter_date_to')}>{input('dateTo', 'date')}</Field>
              <Field label={t('audit.header_actor')}>{input('actor')}</Field>
              <Field label={t('audit.header_ip')}>{input('ip')}</Field>
              <Field label={t('audit.filter_detail')}>{input('detailQuery')}</Field>
              <button type="button" onClick={audit.resetFilters} className="btn-plain min-h-11 self-end px-4 text-sm">{t('audit.reset_filters')}</button>
            </div>
          )}
        </form>

        {loading && logs.length === 0 ? <LoadingSpinner className="py-12" /> : logs.length === 0 ? (
          <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('audit.no_logs')}</p>
        ) : (
          <ul className={cn('card-puffy divide-y divide-pastel-blue/30 overflow-hidden dark:divide-dream-border', loading && 'opacity-60')}>
            {logs.map((log) => (
              <li key={log.id}>
                <button type="button" onClick={() => setSelected(log)} className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-pastel-blue/10 dark:hover:bg-dream-border/40 sm:px-5">
                  <AuditActionIcon action={log.action} size={20} />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words text-sm font-bold text-gray-800 dark:text-white">
                      {labelOf(log.action)}{log.target && <span className="font-semibold text-gray-600 dark:text-gray-300">{t('audit.target_separator')}{log.target}</span>}
                    </span>
                    <span className="block text-sm text-gray-600 dark:text-gray-300">{[log.actor_name || t('common.unknown'), formatDateTZ(log.timestamp), log.ip_address].filter(Boolean).join(' / ')}</span>
                  </span>
                  <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-200">
            {t('audit.page_size')}
            <select value={audit.pageSize} onChange={(event) => audit.changePageSize(Number(event.target.value))} className={cn(INPUT_CLASS, 'w-auto')}>
              {PAGE_SIZES.map((size) => <option key={size} value={size}>{size}</option>)}
            </select>
          </label>
          <div className="flex items-center gap-2">
            <button type="button" aria-label={t('common.prev')} disabled={page <= 1 || loading} onClick={() => audit.setPage(page - 1)} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-0 disabled:opacity-50"><ChevronLeft size={19} aria-hidden="true" /></button>
            <span className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('audit.page_indicator', { page, totalPages, count: total })}</span>
            <button type="button" aria-label={t('common.next')} disabled={page >= totalPages || loading} onClick={() => audit.setPage(page + 1)} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-0 disabled:opacity-50"><ChevronRight size={19} aria-hidden="true" /></button>
          </div>
        </div>
      </div>
      <AuditDetailDrawer log={selected} actionLabel={selected ? labelOf(selected.action) : ''} onClose={() => setSelected(null)} />
    </AppLayout>
  )
}

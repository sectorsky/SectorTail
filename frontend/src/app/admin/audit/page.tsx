'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Security audit log viewer page with pagination, multi-axis filters, CSV/JSON export, and detail drawer.
 * JA: ページネーション、多軸フィルタ、CSV/JSON エクスポート、詳細ドロワーを備えた監査ログビューアページ。
 */

import { useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { ClipboardList, Download, Filter, RefreshCw, RotateCcw, Search } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AuditDetailDrawer from '@/components/admin/AuditDetailDrawer'
import { AuditActionIcon } from '@/components/icons/semanticIcons'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { type AuditLogItem, useAuditLogs } from '@/hooks/useAuditLogs'

const PAGE_SIZE_OPTIONS = [25, 50, 100, 200] as const

export default function AuditPage() {
  const { t } = useI18n()
  const { formatDateTZ, timezone } = useAppSettings()
  const {
    logs,
    total,
    loading,
    exporting,
    actions,
    page,
    setPage,
    pageSize,
    changePageSize,
    totalPages,
    filters,
    updateFilter,
    applySearch,
    resetFilters,
    refresh,
    exportLogs,
  } = useAuditLogs(t)

  const [showAdvanced, setShowAdvanced] = useState(false)
  const [selectedLog, setSelectedLog] = useState<AuditLogItem | null>(null)

  const getActionLabel = (actionName: string): string => {
    const key = `audit.actions.${actionName.replace(/\./g, '_')}`
    const val = t(key)
    return val === key ? actionName : val
  }

  return (
    <AppLayout requiredPermission="menu.audit.read" title={t('audit.title')} maxWidth="standard">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm font-semibold text-gray-500 dark:text-gray-300">
              {t('audit.total_count', { count: total })}
            </p>
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-semibold text-gray-500 dark:bg-dream-surface dark:text-gray-300">
              <YumekawaIcon name="pin" tone="pink" size={13} />
              <span>{timezone}</span>
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={exporting !== null || total === 0}
              onClick={() => void exportLogs('csv')}
              className="btn-puffy inline-flex items-center gap-1.5 px-3 py-2 text-xs font-bold text-gray-700 disabled:opacity-40"
            >
              <Download size={14} />
              <span>{exporting === 'csv' ? t('audit.exporting') : t('audit.export_csv')}</span>
            </button>
            <button
              type="button"
              disabled={exporting !== null || total === 0}
              onClick={() => void exportLogs('json')}
              className="btn-puffy btn-puffy-pink inline-flex items-center gap-1.5 px-3 py-2 text-xs font-bold text-gray-700 disabled:opacity-40"
            >
              <Download size={14} />
              <span>{exporting === 'json' ? t('audit.exporting') : t('audit.export_json')}</span>
            </button>
            <button
              type="button"
              onClick={refresh}
              className="rounded-xl border border-pastel-blue/30 bg-white p-2.5 shadow-sm hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:hover:bg-dream-bg"
              title={t('common.refresh')}
            >
              <RefreshCw size={16} className={`text-gray-500 dark:text-gray-300 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        <div className="card-puffy space-y-3 p-3.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <Search size={16} className="shrink-0 text-gray-400" />
            <input
              value={filters.keyword}
              onChange={(e) => updateFilter('keyword', e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') applySearch() }}
              placeholder={t('common.search')}
              className="min-w-0 flex-1 basis-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white sm:basis-auto"
            />
            <select
              value={filters.action}
              onChange={(e) => updateFilter('action', e.target.value)}
              aria-label={t('audit.action_filter.label')}
              className="min-w-0 flex-1 rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white sm:flex-none"
            >
              <option value="">{t('audit.action_filter.all')}</option>
              {actions.map((value) => (
                <option key={value} value={value}>{getActionLabel(value)}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-2 text-xs font-bold text-gray-600 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
            >
              <Filter size={13} />
              <span>{t('audit.advanced_filters')}</span>
            </button>
            <button type="button" onClick={applySearch} className="btn-puffy shrink-0 px-4 py-2 text-sm font-bold text-gray-700">
              {t('common.search')}
            </button>
          </div>

          {showAdvanced && (
            <div className="grid grid-cols-1 gap-2.5 border-t border-pastel-blue/20 pt-3 dark:border-dream-border sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
              <input
                value={filters.actor}
                onChange={(e) => updateFilter('actor', e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') applySearch() }}
                placeholder={t('audit.filter_actor')}
                className="rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-1.5 text-xs focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <input
                value={filters.ip}
                onChange={(e) => updateFilter('ip', e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') applySearch() }}
                placeholder={t('audit.filter_ip')}
                className="rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-1.5 text-xs focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <input
                value={filters.detailQuery}
                onChange={(e) => updateFilter('detailQuery', e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') applySearch() }}
                placeholder={t('audit.filter_detail')}
                className="rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-1.5 text-xs focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <input
                type="date"
                value={filters.dateFrom}
                onChange={(e) => updateFilter('dateFrom', e.target.value)}
                aria-label={t('audit.filter_date_from')}
                className="rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-1.5 text-xs focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
              />
              <div className="flex items-center gap-2">
                <input
                  type="date"
                  value={filters.dateTo}
                  onChange={(e) => updateFilter('dateTo', e.target.value)}
                  aria-label={t('audit.filter_date_to')}
                  className="min-w-0 flex-1 rounded-xl border-2 border-pastel-blue/30 bg-white px-3 py-1.5 text-xs focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
                />
                <button
                  type="button"
                  onClick={resetFilters}
                  title={t('audit.reset_filters')}
                  className="rounded-xl border border-pastel-blue/30 p-1.5 text-gray-500 hover:bg-pastel-blue/15 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-bg"
                >
                  <RotateCcw size={14} />
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="card-puffy space-y-3 p-4">
          {loading ? (
            <div className="flex justify-center py-12"><LoadingSpinner /></div>
          ) : logs.length === 0 ? (
            <div className="py-10 text-center">
              <ClipboardList size={40} className="mx-auto mb-2 text-gray-300 dark:text-gray-600" />
              <p className="text-gray-400">{t('audit.no_logs')}</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <div className="min-h-[320px] max-h-[calc(100vh-22rem)] min-w-[680px] overflow-y-auto">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 z-10 bg-white dark:bg-dream-surface">
                    <tr className="border-b-2 border-pastel-blue/30 text-left text-xs font-black text-gray-500 dark:text-gray-300">
                      <th className="whitespace-nowrap px-4 py-2">{t('audit.header_action')}</th>
                      <th className="whitespace-nowrap px-4 py-2">{t('audit.header_actor')}</th>
                      <th className="px-4 py-2">{t('audit.header_target')}</th>
                      <th className="whitespace-nowrap px-4 py-2">{t('audit.header_ip')}</th>
                      <th className="whitespace-nowrap px-4 py-2 text-right">{t('audit.header_time')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logs.map((log) => (
                      <tr
                        key={log.id}
                        onClick={() => setSelectedLog(log)}
                        className="cursor-pointer border-b border-pastel-blue/10 align-top transition-colors hover:bg-pastel-blue/10 dark:border-dream-border/40 dark:hover:bg-dream-surface/70"
                      >
                        <td className="whitespace-nowrap px-4 py-3 font-bold text-gray-700 dark:text-white">
                          <span className="inline-flex items-center gap-1.5">
                            <AuditActionIcon action={log.action} size={15} />
                            <span>{getActionLabel(log.action)}</span>
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-xs font-semibold text-gray-500 dark:text-gray-300">
                          {log.actor_name || t('common.unknown')}
                        </td>
                        <td className="px-4 py-3 text-gray-500 dark:text-gray-400">
                          {log.target && <span className="font-semibold text-gray-700 dark:text-gray-200">{log.target}</span>}
                          {log.detail && <span className="ml-2 line-clamp-1 text-xs break-all">{log.detail}</span>}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-gray-400">{log.ip_address}</td>
                        <td className="whitespace-nowrap px-4 py-3 text-right text-xs font-semibold text-gray-400">
                          {formatDateTZ(log.timestamp)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-pastel-blue/20 pt-3 text-xs font-semibold text-gray-500 dark:border-dream-border dark:text-gray-300">
            <div className="flex items-center gap-2">
              <span>{t('audit.page_size')}</span>
              <select
                value={pageSize}
                onChange={(e) => changePageSize(Number(e.target.value))}
                className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-white"
              >
                {PAGE_SIZE_OPTIONS.map((sz) => <option key={sz} value={sz}>{sz}</option>)}
              </select>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-xl border border-pastel-blue/40 bg-white px-3 py-1 font-bold text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-white"
              >
                {t('common.prev')}
              </button>
              <span>{t('audit.page_indicator', { page, totalPages })}</span>
              <button
                type="button"
                disabled={page >= totalPages || loading}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded-xl border border-pastel-blue/40 bg-white px-3 py-1 font-bold text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-white"
              >
                {t('common.next')}
              </button>
            </div>
          </div>
        </div>
      </div>

      <AnimatePresence>
        {selectedLog && (
          <AuditDetailDrawer
            log={selectedLog}
            actionLabel={getActionLabel(selectedLog.action)}
            onClose={() => setSelectedLog(null)}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}

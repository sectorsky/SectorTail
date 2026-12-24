'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The end of one log file, with search and automatic reloading. Files inside a ZIP archive can be read directly.
 * JA: 1 つのログファイルの末尾を表示し、検索と自動更新ができる。ZIP に入ったログも、そのまま読める。
 */
import type { ReactNode } from 'react'
import { Archive, Copy, Download, RefreshCw, Search } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ActionMenu from '@/components/ui/ActionMenu'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { AUTO_REFRESH_OPTIONS, type AdminLogSeverityFilter, type useAdminLogs } from '@/hooks/useAdminLogs'
import { CONSOLE_VIEWPORT_BG_CLS, getLogLineColorClass } from '@/lib/logClassifier'
import { cn, formatBytes } from '@/lib/utils'

const LINE_OPTIONS = [100, 200, 500, 1000, 2000]
const LEVELS: AdminLogSeverityFilter[] = ['ALL', 'ERROR', 'WARN', 'INFO', 'DEBUG']

export default function AdminLogPreviewPanel({ state }: { state: ReturnType<typeof useAdminLogs> }) {
  const { t } = useI18n()
  const { selectedFile: file, archiveEntries, selectedArchiveEntry: entry, tailData, filteredLines, loadingTail, lineLimit } = state
  if (!file) {
    return <section className="card-puffy flex min-h-64 items-center justify-center p-6 text-center text-sm font-semibold text-gray-700 dark:text-gray-200 xl:h-full">{t('admin_logs.preview_select')}</section>
  }
  const isZip = file.filename.toLowerCase().endsWith('.zip')
  const saving = state.downloadingFile === file.filename
  const select = (label: string, value: string | number, onChange: (value: string) => void, options: ReactNode, className?: string) => (
    <label className={cn('flex min-w-0 items-center gap-2 text-sm text-gray-700 dark:text-gray-200', className)}>
      <span className="shrink-0">{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)} className={cn(INPUT_CLASS, 'min-w-0 px-3 text-sm')}>{options}</select>
    </label>
  )
  const message = loadingTail ? null
    : isZip && archiveEntries.length === 0 ? 'admin_logs.archive_empty'
      : !tailData || tailData.lines.length === 0 ? 'admin_logs.preview_empty'
        : filteredLines.length === 0 ? 'admin_logs.no_matching_lines' : null

  return (
    <section className="card-puffy flex flex-col overflow-hidden xl:h-full xl:min-h-0">
      <div className="shrink-0 space-y-3 p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="break-all text-base font-extrabold text-gray-800 dark:text-white">{file.filename}</h2>
            {tailData && (
              <p className="text-sm text-gray-600 dark:text-gray-300">
                {t('admin_logs.line_count', { count: tailData.line_count })} / {formatBytes(tailData.size_bytes)}
                {filteredLines.length !== tailData.lines.length && ` / ${t('admin_logs.filtered_count', { count: filteredLines.length })}`}
              </p>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button type="button" disabled={saving} onClick={() => void (isZip && entry ? state.downloadArchiveEntry(file.filename, entry) : state.downloadFile(file.filename))} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
              <Download size={16} aria-hidden="true" /> {t('admin_logs.download_btn')}
            </button>
            <ActionMenu
              label={t('admin_logs.more_actions')}
              items={[
                { key: 'refresh', label: t('admin_logs.refresh'), icon: RefreshCw, disabled: loadingTail, onSelect: () => void state.loadTail(file, lineLimit, entry) },
                { key: 'copy', label: t('admin_logs.copy_shown'), icon: Copy, disabled: filteredLines.length === 0, onSelect: () => void state.copyVisibleLines() },
                { key: 'zip', label: t('admin_logs.download_archive_btn'), icon: Archive, hidden: !isZip, disabled: saving, onSelect: () => void state.downloadFile(file.filename) },
              ]}
            />
          </div>
        </div>
        {isZip && archiveEntries.length > 0 && select(t('admin_logs.archive_entry'), entry ?? '', state.selectArchiveEntry, archiveEntries.map((item) => (
          <option key={item.name} value={item.name}>{item.name} ({formatBytes(item.size_bytes)})</option>
        )))}
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-[1fr_auto_auto_auto]">
          <div className="relative min-w-0">
            <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
            <input type="search" value={state.searchQuery} onChange={(event) => state.setSearchQuery(event.target.value)} aria-label={t('admin_logs.search_placeholder')} placeholder={t('admin_logs.search_placeholder')} className={cn(INPUT_CLASS, 'pl-10 text-sm')} />
          </div>
          {select(t('admin_logs.level'), state.levelFilter, (value) => state.setLevelFilter(value as AdminLogSeverityFilter), LEVELS.map((level) => (
            <option key={level} value={level}>{t(`admin_logs.level_${level.toLowerCase()}`)}</option>
          )))}
          {select(t('admin_logs.preview_lines'), lineLimit, (value) => state.changeLineLimit(Number(value)), LINE_OPTIONS.map((count) => <option key={count} value={count}>{count}</option>))}
          {select(t('admin_logs.auto_refresh'), state.autoRefreshMs, (value) => state.setAutoRefreshMs(Number(value)), AUTO_REFRESH_OPTIONS.map((ms) => (
            <option key={ms} value={ms}>{ms === 0 ? t('admin_logs.auto_refresh_off') : t('admin_logs.every_seconds', { count: ms / 1000 })}</option>
          )))}
        </div>
      </div>
      <div className={cn('h-[28rem] overflow-auto p-3 font-mono text-xs leading-5 xl:h-auto xl:min-h-0 xl:flex-1', CONSOLE_VIEWPORT_BG_CLS)}>
        {loadingTail ? <LoadingSpinner className="py-16" /> : message ? (
          <p className="py-16 text-center font-sans text-sm font-semibold text-gray-700 dark:text-gray-200">{t(message)}</p>
        ) : filteredLines.map(({ lineNumber, line }) => (
          <div key={lineNumber} className="flex gap-3 rounded-lg px-1 py-0.5 hover:bg-pastel-blue/10 dark:hover:bg-white/5">
            <span className="w-9 shrink-0 select-none text-right text-gray-500 dark:text-gray-400">{lineNumber}</span>
            <span className={cn('min-w-0 whitespace-pre-wrap [overflow-wrap:anywhere]', getLogLineColorClass(line))}>{line}</span>
          </div>
        ))}
      </div>
    </section>
  )
}

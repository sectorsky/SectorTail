'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Live tail and ZIP archive preview panel with search, severity filtering, auto-refresh, and copy controls for system logs.
 * JA: 検索・レベル絞り込み・自動更新・コピー操作に対応した管理者向けシステムログ末尾および ZIP アーカイブプレビューパネル。
 */

import { Archive, Copy, Download, FileText, RefreshCw, Search, X } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import AdminLogSourceBadge from '@/components/logs/AdminLogSourceBadge'
import { useI18n } from '@/contexts/I18nContext'
import {
  AUTO_REFRESH_OPTIONS,
  type AdminLogSeverityFilter,
  type FilteredLogLine,
} from '@/hooks/useAdminLogs'
import type {
  AdminLogArchiveEntry,
  AdminLogFileItem,
  AdminLogTailResponse,
} from '@/lib/api'
import {
  CONSOLE_HEADER_BG_CLS,
  CONSOLE_VIEWPORT_BG_CLS,
  getLogLineColorClass,
} from '@/lib/logClassifier'
import { cn, formatBytes } from '@/lib/utils'

export { default as AdminLogSettingsModal } from './AdminLogSettingsModal'

const TAIL_LINE_OPTIONS = [100, 200, 500, 1000, 2000] as const
const SEVERITY_OPTIONS: AdminLogSeverityFilter[] = ['ALL', 'ERROR', 'WARN', 'INFO', 'DEBUG']

interface AdminLogPreviewPanelProps {
  selectedFile: AdminLogFileItem | null
  archiveEntries: AdminLogArchiveEntry[]
  selectedArchiveEntry: string | null
  tailData: AdminLogTailResponse | null
  filteredLines: FilteredLogLine[]
  loading: boolean
  lineLimit: number
  autoRefreshMs: number
  searchQuery: string
  levelFilter: AdminLogSeverityFilter
  downloadingFile: string | null
  onSelectArchiveEntry: (entry: string) => void
  onLineLimitChange: (lines: number) => void
  onAutoRefreshChange: (ms: number) => void
  onSearchQueryChange: (q: string) => void
  onLevelFilterChange: (level: AdminLogSeverityFilter) => void
  onCopyVisible: () => void
  onRefresh: () => void
  onDownload: (filename: string) => void
  onDownloadArchiveEntry: (filename: string, entry: string) => void
}

/**
 * EN: Preview console inspecting active .log files or log members inside monthly compressed .zip archives.
 * JA: 通常ログファイルおよび月別圧縮 .zip アーカイブ内のログエントリをその場で表示・検索・自動更新できるプレビューパネル。
 */
export default function AdminLogPreviewPanel({
  selectedFile,
  archiveEntries,
  selectedArchiveEntry,
  tailData,
  filteredLines,
  loading,
  lineLimit,
  autoRefreshMs,
  searchQuery,
  levelFilter,
  downloadingFile,
  onSelectArchiveEntry,
  onLineLimitChange,
  onAutoRefreshChange,
  onSearchQueryChange,
  onLevelFilterChange,
  onCopyVisible,
  onRefresh,
  onDownload,
  onDownloadArchiveEntry,
}: AdminLogPreviewPanelProps) {
  const { t } = useI18n()
  const isZip = Boolean(selectedFile?.filename.toLowerCase().endsWith('.zip'))
  const isDownloading = Boolean(selectedFile && downloadingFile === selectedFile.filename)

  return (
    <section className="card-puffy flex flex-col overflow-hidden xl:h-full xl:min-h-0">
      <div className={cn('shrink-0 space-y-2.5 px-4 py-3', CONSOLE_HEADER_BG_CLS)}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex items-center gap-2">
            {isZip ? (
              <Archive size={16} className="shrink-0 text-pink-500 dark:text-dream-neon-pink" />
            ) : (
              <FileText size={16} className="shrink-0 text-blue-500 dark:text-dream-neon-blue" />
            )}
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="truncate text-sm font-black text-gray-800 dark:text-white">
                  {selectedFile ? selectedFile.filename : t('admin_logs.preview_title')}
                </h2>
                {selectedFile && (
                  <AdminLogSourceBadge category={selectedFile.category} filename={selectedFile.filename} t={t} />
                )}
                {isZip && (
                  <span className="rounded-full bg-pastel-pink/35 px-2 py-0.5 text-[10px] font-black text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink">
                    {t('admin_logs.archive_badge')}
                  </span>
                )}
              </div>
              {tailData && (
                <p className="text-[11px] font-semibold text-gray-500 dark:text-gray-300">
                  {selectedArchiveEntry ? `${selectedArchiveEntry} · ` : ''}
                  {t('admin_logs.line_count', { count: tailData.line_count })} · {formatBytes(tailData.size_bytes)}
                  {filteredLines.length !== tailData.lines.length && ` · ${t('admin_logs.filtered_count', { count: filteredLines.length })}`}
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isZip && archiveEntries.length > 0 && (
              <label className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
                <span>{t('admin_logs.archive_entry')}</span>
                <select
                  aria-label={t('admin_logs.archive_entry')}
                  value={selectedArchiveEntry ?? ''}
                  disabled={loading}
                  onChange={(e) => onSelectArchiveEntry(e.target.value)}
                  className="max-w-[190px] rounded-xl border-2 border-pastel-pink/50 bg-white px-2 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                >
                  {archiveEntries.map((item) => (
                    <option key={item.name} value={item.name}>
                      {item.name} ({formatBytes(item.size_bytes)})
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label className="flex items-center gap-1 text-xs font-bold text-gray-600 dark:text-gray-300">
              <span>{t('admin_logs.preview_lines')}</span>
              <select
                value={lineLimit}
                disabled={!selectedFile || loading}
                onChange={(e) => onLineLimitChange(Number(e.target.value))}
                className="rounded-xl border-2 border-pastel-blue/40 bg-white px-2 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                {TAIL_LINE_OPTIONS.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </label>

            <label className="flex items-center gap-1 text-xs font-bold text-gray-600 dark:text-gray-300">
              <span>{t('admin_logs.auto_refresh')}</span>
              <select
                value={autoRefreshMs}
                disabled={!selectedFile}
                onChange={(e) => onAutoRefreshChange(Number(e.target.value))}
                className="rounded-xl border-2 border-pastel-blue/40 bg-white px-2 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                {AUTO_REFRESH_OPTIONS.map((ms) => (
                  <option key={ms} value={ms}>
                    {ms === 0 ? t('admin_logs.auto_refresh_off') : `${ms / 1000}s`}
                  </option>
                ))}
              </select>
            </label>

            <button
              type="button"
              disabled={!selectedFile || loading}
              onClick={onRefresh}
              className="btn-puffy inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              <span>{t('admin_logs.refresh')}</span>
            </button>

            <button
              type="button"
              disabled={filteredLines.length === 0}
              onClick={onCopyVisible}
              className="btn-puffy inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <Copy size={13} />
              <span>{t('common.copy')}</span>
            </button>

            {selectedFile && isZip && selectedArchiveEntry && (
              <button
                type="button"
                disabled={isDownloading}
                onClick={() => onDownloadArchiveEntry(selectedFile.filename, selectedArchiveEntry)}
                className="btn-puffy inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
              >
                <Download size={13} />
                <span>{t('admin_logs.download_entry_btn')}</span>
              </button>
            )}

            {selectedFile && (
              <button
                type="button"
                disabled={isDownloading}
                onClick={() => onDownload(selectedFile.filename)}
                className="btn-puffy btn-puffy-pink inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
              >
                <Download size={13} />
                <span>{isZip ? t('admin_logs.download_archive_btn') : t('admin_logs.download_btn')}</span>
              </button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[180px] flex-1">
            <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchQueryChange(e.target.value)}
              placeholder={t('admin_logs.search_placeholder')}
              className="w-full rounded-xl border border-pastel-blue/40 bg-white py-1 pl-8 pr-7 text-xs font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => onSearchQueryChange('')}
                aria-label={t('common.clear')}
                className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
              >
                <X size={12} />
              </button>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            {SEVERITY_OPTIONS.map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => onLevelFilterChange(lvl)}
                className={cn(
                  'rounded-full border px-2.5 py-0.5 text-[11px] font-bold transition-colors',
                  levelFilter === lvl
                    ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                    : 'border-pastel-blue/25 bg-white/80 text-gray-500 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300',
                )}
              >
                {lvl === 'ALL' ? t('admin_logs.level_all') : lvl}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className={cn('h-[420px] overflow-auto p-3 font-mono text-xs leading-5 xl:h-auto xl:min-h-0 xl:flex-1', CONSOLE_VIEWPORT_BG_CLS)}>
        {!selectedFile ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_select')}
          </div>
        ) : loading ? (
          <div className="flex h-full items-center justify-center"><LoadingSpinner /></div>
        ) : isZip && archiveEntries.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.archive_empty')}
          </div>
        ) : !tailData || tailData.lines.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_empty')}
          </div>
        ) : filteredLines.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.no_matching_lines')}
          </div>
        ) : (
          <div className="space-y-0.5">
            {filteredLines.map(({ lineNumber, line }) => (
              <div
                key={`${lineNumber}-${line.slice(0, 24)}`}
                className="flex gap-3 rounded-lg px-2 py-0.5 hover:bg-pastel-blue/10 dark:hover:bg-white/5"
              >
                <span className="w-10 shrink-0 select-none text-right text-[11px] text-gray-400 dark:text-gray-500">
                  {lineNumber}
                </span>
                <span className={cn('whitespace-pre-wrap break-all', getLogLineColorClass(line))}>
                  {line}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}

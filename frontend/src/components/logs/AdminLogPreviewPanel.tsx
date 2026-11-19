'use client'

/**
 * EN: Live tail and ZIP archive preview panel for administrator system logs.
 * JA: 管理者向けシステムログのライブ末尾および ZIP アーカイブ内ログプレビューパネル。
 */

import { Archive, Download, FileText, RefreshCw } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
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

const TAIL_LINE_OPTIONS = [100, 200, 500] as const

interface AdminLogPreviewPanelProps {
  selectedFile: AdminLogFileItem | null
  archiveEntries: AdminLogArchiveEntry[]
  selectedArchiveEntry: string | null
  tailData: AdminLogTailResponse | null
  loading: boolean
  lineLimit: number
  downloadingFile: string | null
  onSelectArchiveEntry: (entry: string) => void
  onLineLimitChange: (lines: number) => void
  onRefresh: () => void
  onDownload: (filename: string) => void
  onDownloadArchiveEntry: (filename: string, entry: string) => void
}

/**
 * EN: Preview console inspecting active .log files or log members inside monthly compressed .zip archives.
 * JA: 通常ログファイルおよび月別圧縮 .zip アーカイブ内のログエントリをその場で表示・操作するプレビューパネル。
 */
export default function AdminLogPreviewPanel({
  selectedFile,
  archiveEntries,
  selectedArchiveEntry,
  tailData,
  loading,
  lineLimit,
  downloadingFile,
  onSelectArchiveEntry,
  onLineLimitChange,
  onRefresh,
  onDownload,
  onDownloadArchiveEntry,
}: AdminLogPreviewPanelProps) {
  const { t } = useI18n()
  const isZip = Boolean(selectedFile?.filename.toLowerCase().endsWith('.zip'))
  const isDownloading = Boolean(selectedFile && downloadingFile === selectedFile.filename)

  return (
    <section className="card-puffy overflow-hidden">
      <div className={cn('flex flex-wrap items-center justify-between gap-3 px-4 py-3', CONSOLE_HEADER_BG_CLS)}>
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
                className="max-w-[210px] rounded-xl border-2 border-pastel-pink/50 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                {archiveEntries.map((item) => (
                  <option key={item.name} value={item.name}>
                    {item.name} ({formatBytes(item.size_bytes)})
                  </option>
                ))}
              </select>
            </label>
          )}

          <label className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
            <span>{t('admin_logs.preview_lines')}</span>
            <select
              value={lineLimit}
              disabled={!selectedFile || loading}
              onChange={(e) => onLineLimitChange(Number(e.target.value))}
              className="rounded-xl border-2 border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            >
              {TAIL_LINE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            disabled={!selectedFile || loading}
            onClick={onRefresh}
            className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>{t('admin_logs.refresh')}</span>
          </button>

          {selectedFile && isZip && selectedArchiveEntry && (
            <button
              type="button"
              disabled={isDownloading}
              onClick={() => onDownloadArchiveEntry(selectedFile.filename, selectedArchiveEntry)}
              className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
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
              className="btn-puffy btn-puffy-pink inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <Download size={13} />
              <span>{isZip ? t('admin_logs.download_archive_btn') : t('admin_logs.download_btn')}</span>
            </button>
          )}
        </div>
      </div>

      <div className={cn('h-[420px] overflow-auto p-3 font-mono text-xs leading-5', CONSOLE_VIEWPORT_BG_CLS)}>
        {!selectedFile ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_select')}
          </div>
        ) : loading ? (
          <div className="flex h-full items-center justify-center">
            <LoadingSpinner />
          </div>
        ) : isZip && archiveEntries.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.archive_empty')}
          </div>
        ) : !tailData || tailData.lines.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_empty')}
          </div>
        ) : (
          <div className="space-y-0.5">
            {tailData.lines.map((line, index) => (
              <div
                key={`${index}-${line.slice(0, 24)}`}
                className="flex gap-3 rounded-lg px-2 py-0.5 hover:bg-pastel-blue/10 dark:hover:bg-white/5"
              >
                <span className="w-10 shrink-0 select-none text-right text-[11px] text-gray-400 dark:text-gray-500">
                  {index + 1}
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

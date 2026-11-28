'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Toolbar component for the server log viewer providing categorized file selection, crash report quick access, level filtering (including OTHER), labeled regex/case search options with tooltips, view mode switch, and IP masking controls.
 * JA: カテゴリ別ファイル選択プルダウン、クラッシュレポート即時表示、OTHERを含むレベル絞り込み、ツールチップ付きの検索オプション（大文字小文字区別・正規表現）、表示モード切替、およびIPマスク制御を提供するログビューア用ツールバー。
 */

import {
  AlertTriangle, CaseSensitive, ChevronDown, ChevronUp, Copy, Download,
  FileText, Filter, ListFilter, RefreshCw, Regex, Search, ShieldAlert, WrapText, X,
} from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { SERVER_LOG_TAIL_OPTIONS, type LogFilterLevel, type LogViewMode } from '@/hooks/useServerLogs'
import { formatLogOptionLabel } from '@/lib/logIpRedactor'
import { cn } from '@/lib/utils'
import type { ServerLogFileItem } from '@/types'

export interface ServerLogsToolbarProps {
  t: (key: string, params?: Record<string, string | number>) => string
  locale: string
  timezone: string
  activeFiles: ServerLogFileItem[]
  archiveFiles: ServerLogFileItem[]
  crashReportFiles: ServerLogFileItem[]
  selectedLogId: string
  onSelectLogId: (logId: string) => void
  loadingFiles: boolean
  loadingContent: boolean
  downloading: boolean
  onRefresh: () => void
  onOpenLatestCrashReport: () => void
  levelFilter: LogFilterLevel
  onChangeLevelFilter: (level: LogFilterLevel) => void
  levelCounts: Record<string, number>
  searchQuery: string
  onChangeSearchQuery: (query: string) => void
  caseSensitive: boolean
  onToggleCaseSensitive: () => void
  useRegex: boolean
  onToggleUseRegex: () => void
  regexError: string | null
  matchCount: number
  activeMatchIndex: number
  onPrevMatch: () => void
  onNextMatch: () => void
  viewMode: LogViewMode
  onChangeViewMode: (mode: LogViewMode) => void
  wordWrap: boolean
  onToggleWordWrap: () => void
  maskIp: boolean
  onToggleMaskIp: () => void
  tailLines: number
  onChangeTailLines: (lines: number) => void
  onCopyLogs: () => void
  onDownloadLog: (decompress?: boolean) => void
  hasLines: boolean
}

export default function ServerLogsToolbar(props: ServerLogsToolbarProps) {
  const {
    t, locale, timezone, activeFiles, archiveFiles, crashReportFiles,
    selectedLogId, onSelectLogId, loadingFiles, loadingContent, downloading,
    onRefresh, onOpenLatestCrashReport, levelFilter, onChangeLevelFilter, levelCounts,
    searchQuery, onChangeSearchQuery, caseSensitive, onToggleCaseSensitive,
    useRegex, onToggleUseRegex, regexError, matchCount, activeMatchIndex,
    onPrevMatch, onNextMatch, viewMode, onChangeViewMode, wordWrap, onToggleWordWrap,
    maskIp, onToggleMaskIp, tailLines, onChangeTailLines, onCopyLogs, onDownloadLog, hasLines,
  } = props
  const isSelectedGz = selectedLogId.toLowerCase().endsWith('.gz')

  const levelItems: { key: LogFilterLevel; label: string; count: number; activeCls: string }[] = [
    { key: 'ALL', label: t('server_logs.level_all'), count: levelCounts.ALL ?? 0, activeCls: 'bg-pastel-blue/40 text-gray-800 border-pastel-blue dark:bg-dream-neon-blue/25 dark:text-white dark:border-dream-neon-blue/60' },
    { key: 'INFO', label: 'INFO', count: levelCounts.INFO ?? 0, activeCls: 'bg-blue-100 text-blue-700 border-blue-300 dark:bg-blue-900/40 dark:text-blue-300 dark:border-blue-500/50' },
    { key: 'WARN', label: 'WARN', count: levelCounts.WARN ?? 0, activeCls: 'bg-yellow-100 text-yellow-800 border-yellow-300 dark:bg-yellow-900/40 dark:text-yellow-300 dark:border-yellow-500/50' },
    { key: 'ERROR', label: t('server_logs.level_error'), count: levelCounts.ERROR ?? 0, activeCls: 'bg-red-100 text-red-700 border-red-300 dark:bg-red-900/40 dark:text-red-300 dark:border-red-500/50' },
    { key: 'DEBUG', label: 'DEBUG', count: levelCounts.DEBUG ?? 0, activeCls: 'bg-purple-100 text-purple-700 border-purple-300 dark:bg-purple-900/40 dark:text-purple-300 dark:border-purple-500/50' },
    { key: 'OTHER', label: t('server_logs.level_other'), count: levelCounts.OTHER ?? 0, activeCls: 'bg-gray-200 text-gray-800 border-gray-400 dark:bg-gray-700/60 dark:text-gray-100 dark:border-gray-500/60' },
  ]

  const categoryGroups = [
    { label: t('server_logs.category_active'), items: activeFiles },
    { label: t('server_logs.category_archive'), items: archiveFiles },
    { label: t('server_logs.category_crash_report'), items: crashReportFiles },
  ]

  return (
    <div className="card-puffy shrink-0 space-y-2.5 p-3 sm:p-4">
      {/* EN: Top row with categorized file selector dropdown, refresh button, crash report quick button, and export actions.
          JA: カテゴリ別ファイル選択プルダウン、再読み込み、クラッシュレポート即時表示、およびコピー・ダウンロード操作の上段行。 */}
      <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          <div className="flex min-w-[220px] flex-1 items-center gap-2 sm:max-w-xl xl:max-w-2xl">
            <FileText size={18} className="shrink-0 text-blue-400" />
            <select
              aria-label={t('server_logs.select_file_aria')}
              value={selectedLogId}
              onChange={(e) => onSelectLogId(e.target.value)}
              disabled={loadingFiles}
              className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-sm focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-white sm:text-sm"
            >
              {categoryGroups.map((group) =>
                group.items.length > 0 ? (
                  <optgroup key={group.label} label={group.label}>
                    {group.items.map((item) => (
                      <option key={item.id} value={item.id}>{formatLogOptionLabel(item, locale, timezone, t)}</option>
                    ))}
                  </optgroup>
                ) : null,
              )}
            </select>
          </div>

          <button type="button" onClick={onRefresh} disabled={loadingFiles || loadingContent} title={t('server_logs.refresh')} className="flex items-center gap-1.5 rounded-2xl border border-pastel-blue/50 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
            <RefreshCw size={14} className={cn((loadingFiles || loadingContent) && 'animate-spin')} />
            <span>{t('server_logs.refresh')}</span>
          </button>

          {crashReportFiles.length > 0 && (
            <button type="button" onClick={onOpenLatestCrashReport} className="flex items-center gap-1.5 rounded-2xl border border-red-300 bg-red-100/90 px-3.5 py-2 text-xs font-black text-red-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-red-200/80 dark:border-red-500/40 dark:bg-red-900/30 dark:text-red-300">
              <AlertTriangle size={14} />
              <span>{t('server_logs.crash_reports_quick_btn', { count: crashReportFiles.length })}</span>
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1 rounded-2xl border border-pastel-blue/40 bg-white px-2.5 py-1.5 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
            <span>{t('server_logs.tail_lines')}</span>
            <select
              value={tailLines}
              disabled={loadingContent}
              onChange={(e) => onChangeTailLines(Number(e.target.value))}
              className="bg-transparent font-black text-gray-800 focus:outline-none dark:text-white"
            >
              {SERVER_LOG_TAIL_OPTIONS.map((cnt) => <option key={cnt} value={cnt}>{cnt}</option>)}
            </select>
          </label>
          <button type="button" onClick={onCopyLogs} disabled={!hasLines} className="flex items-center gap-1.5 rounded-2xl border border-pastel-blue/50 bg-white px-3.5 py-2 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
            <Copy size={13} />
            <span>{t('server_logs.copy_visible')}</span>
          </button>
          <button type="button" onClick={() => onDownloadLog(true)} disabled={!selectedLogId || downloading} className="btn-puffy flex items-center gap-1.5 rounded-2xl px-4 py-2 text-xs font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50">
            <Download size={13} />
            <span>{downloading ? t('server_logs.downloading') : t('server_logs.download_file')}</span>
          </button>
          {isSelectedGz && (
            <button type="button" onClick={() => onDownloadLog(false)} disabled={!selectedLogId || downloading} className="flex items-center gap-1.5 rounded-2xl border border-pastel-pink/50 bg-white px-3 py-2 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-pink/15 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
              <Download size={13} />
              <span>{t('server_logs.download_raw_gz')}</span>
            </button>
          )}
        </div>
      </div>

      {/* EN: Filter pills, view controls, search input, regex/case toggles, and match navigation grouped cleanly.
          JA: レベルフィルタ・表示切替・検索入力・一致ジャンプ操作をまとめたツールバー下部領域。 */}
      <div className="space-y-2.5 border-t border-pastel-blue/30 pt-2.5 dark:border-dream-border/60">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-400">
            <Filter size={13} />
            {t('server_logs.level_filter_label')}
          </span>
          {levelItems.map((item) => (
            <button
              key={item.key}
              type="button"
              aria-pressed={levelFilter === item.key}
              onClick={() => onChangeLevelFilter(item.key)}
              className={cn(
                'flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-black transition-all',
                levelFilter === item.key
                  ? item.activeCls
                  : 'border-gray-200 bg-white/70 text-gray-500 hover:bg-gray-100 dark:border-dream-border dark:bg-dream-bg/50 dark:text-gray-400 dark:hover:bg-dream-bg',
              )}
            >
              <span>{item.label}</span>
              <span className="rounded-full bg-black/10 px-1.5 py-0.2 text-[10px] font-extrabold dark:bg-white/10">{item.count}</span>
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-2xl border border-pastel-blue/50 bg-gray-100/80 p-0.5 dark:border-dream-border dark:bg-dream-bg">
            <button type="button" onClick={() => onChangeViewMode('context')} title={t('server_logs.mode_context_hint')} className={cn('flex items-center gap-1 rounded-xl px-2.5 py-1 text-xs font-bold transition-all', viewMode === 'context' ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white' : 'text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200')}>
              <FileText size={12} />
              <span>{t('server_logs.mode_context')}</span>
            </button>
            <button type="button" onClick={() => onChangeViewMode('filter')} title={t('server_logs.mode_filter_hint')} className={cn('flex items-center gap-1 rounded-xl px-2.5 py-1 text-xs font-bold transition-all', viewMode === 'filter' ? 'bg-white text-gray-800 shadow-sm dark:bg-dream-surface dark:text-white' : 'text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200')}>
              <ListFilter size={12} />
              <span>{t('server_logs.mode_filter')}</span>
            </button>
          </div>

          <button type="button" onClick={onToggleWordWrap} className={cn('flex items-center gap-1 rounded-xl border px-2.5 py-1.5 text-xs font-bold transition-all', wordWrap ? 'border-pastel-blue bg-pastel-blue/30 text-gray-800 dark:border-dream-neon-blue/60 dark:bg-dream-neon-blue/20 dark:text-white' : 'border-gray-200 bg-white text-gray-500 dark:border-dream-border dark:bg-dream-bg dark:text-gray-400')}>
            <WrapText size={13} />
            <span>{t('server_logs.word_wrap')}</span>
          </button>

          <button type="button" onClick={onToggleMaskIp} title={t('server_logs.mask_ip_hint')} className={cn('flex items-center gap-1 rounded-xl border px-2.5 py-1.5 text-xs font-bold transition-all', maskIp ? 'border-green-400 bg-pastel-green/50 text-green-900 dark:border-dream-neon-green/60 dark:bg-green-900/30 dark:text-green-300' : 'border-gray-200 bg-white text-gray-500 dark:border-dream-border dark:bg-dream-bg dark:text-gray-400')}>
            <ShieldAlert size={13} />
            <span>{t('server_logs.mask_ip')}</span>
          </button>
        </div>
      </div>

      {/* EN: Search input row with labeled Case Sensitive and Regex buttons, match counter, and prev/next jump buttons.
          JA: 検索入力欄、大文字・小文字区別・正規表現トグル、一致件数、および前後ジャンプボタンの下段行。 */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1 xl:max-w-md">
          <Search size={14} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onChangeSearchQuery(e.target.value)}
            placeholder={t('server_logs.search_placeholder')}
            className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white py-2 pl-9 pr-10 text-xs font-semibold text-gray-700 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white sm:text-sm"
          />
          {searchQuery && (
            <button type="button" onClick={() => onChangeSearchQuery('')} title={t('server_logs.clear_search')} aria-label={t('server_logs.clear_search')} className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600 dark:hover:bg-dream-surface dark:hover:text-gray-200">
              <X size={14} />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            aria-pressed={caseSensitive}
            aria-label={t('server_logs.case_sensitive_desc')}
            title={t('server_logs.case_sensitive_desc')}
            onClick={onToggleCaseSensitive}
            className={cn(
              'flex items-center gap-1.5 rounded-2xl border-2 px-3 py-1.5 text-xs font-bold transition-all',
              caseSensitive
                ? 'border-blue-400 bg-pastel-blue/65 text-blue-950 shadow-sm dark:border-dream-neon-blue dark:bg-dream-neon-blue/30 dark:text-white'
                : 'border-gray-200 bg-white/80 text-gray-600 hover:border-pastel-blue/60 hover:text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300',
            )}
          >
            <CaseSensitive size={14} className="shrink-0" />
            <span>{t('server_logs.case_sensitive_label')}</span>
            <span className={cn('rounded-full px-1.5 py-0.2 text-[10px] font-black', caseSensitive ? 'bg-blue-600 text-white dark:bg-dream-neon-blue dark:text-gray-950' : 'bg-gray-200 text-gray-600 dark:bg-dream-surface dark:text-gray-400')}>
              {caseSensitive ? t('server_logs.option_on') : t('server_logs.option_off')}
            </span>
            <Tooltip text={t('server_logs.case_sensitive_desc')} ariaLabel={t('server_logs.case_sensitive')} />
          </button>

          <button
            type="button"
            aria-pressed={useRegex}
            aria-label={t('server_logs.use_regex_desc')}
            title={t('server_logs.use_regex_desc')}
            onClick={onToggleUseRegex}
            className={cn(
              'flex items-center gap-1.5 rounded-2xl border-2 px-3 py-1.5 text-xs font-bold transition-all',
              useRegex
                ? 'border-purple-400 bg-pastel-purple/65 text-purple-950 shadow-sm dark:border-dream-neon-purple dark:bg-dream-neon-purple/30 dark:text-white'
                : 'border-gray-200 bg-white/80 text-gray-600 hover:border-pastel-purple/60 hover:text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300',
            )}
          >
            <Regex size={14} className="shrink-0" />
            <span>{t('server_logs.use_regex_label')}</span>
            <span className={cn('rounded-full px-1.5 py-0.2 text-[10px] font-black', useRegex ? 'bg-purple-600 text-white dark:bg-dream-neon-purple dark:text-gray-950' : 'bg-gray-200 text-gray-600 dark:bg-dream-surface dark:text-gray-400')}>
              {useRegex ? t('server_logs.option_on') : t('server_logs.option_off')}
            </span>
            <Tooltip text={t('server_logs.use_regex_desc')} example="Exception|Error" ariaLabel={t('server_logs.use_regex')} />
          </button>
        </div>

        <div className="flex items-center gap-1.5 lg:ml-auto">
          <span className="rounded-xl bg-gray-100 px-3 py-1.5 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
            {matchCount > 0 ? t('server_logs.match_count', { current: activeMatchIndex + 1, total: matchCount }) : t('server_logs.match_none')}
          </span>
          <button type="button" onClick={onPrevMatch} disabled={matchCount === 0} title={t('server_logs.prev_match')} aria-label={t('server_logs.prev_match')} className="rounded-xl border border-pastel-blue/40 bg-white p-2 text-gray-600 shadow-sm transition-all hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300">
            <ChevronUp size={14} />
          </button>
          <button type="button" onClick={onNextMatch} disabled={matchCount === 0} title={t('server_logs.next_match')} aria-label={t('server_logs.next_match')} className="rounded-xl border border-pastel-blue/40 bg-white p-2 text-gray-600 shadow-sm transition-all hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300">
            <ChevronDown size={14} />
          </button>
        </div>
      </div>
      </div>

      {regexError && <p className="text-xs font-bold text-red-500 dark:text-red-400">{t('server_logs.regex_error', { error: regexError })}</p>}
    </div>
  )
}

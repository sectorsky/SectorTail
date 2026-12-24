'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Controls above a saved log: which file, how serious the lines, and a search. Everything about how the lines are
 *     shown is kept in the advanced section.
 * JA: 保存済みログの操作部。どのファイルか、どの重要度か、検索語の 3 つを先に示し、行の見せ方に関する項目は
 *     「くわしい設定」にまとめる。
 */
import { AlertTriangle, ChevronDown, ChevronUp, Copy, Download, FileArchive, RefreshCw, Search, X } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import AdvancedSection from '@/components/ui/AdvancedSection'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import Switch from '@/components/ui/Switch'
import { SERVER_LOG_TAIL_OPTIONS, type LogFilterLevel, type LogViewMode } from '@/hooks/useServerLogs'
import { formatLogOptionLabel } from '@/lib/logIpRedactor'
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

const LEVELS: LogFilterLevel[] = ['ALL', 'ERROR', 'WARN', 'INFO', 'DEBUG', 'OTHER']
const FIELD =
  'min-h-11 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3 text-sm font-bold text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white'
const ICON_BUTTON = 'btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-2.5 disabled:opacity-50'

export default function ServerLogsToolbar(props: ServerLogsToolbarProps) {
  const { t, crashReportFiles, selectedLogId, downloading, searchQuery, matchCount } = props
  const busy = props.loadingFiles || props.loadingContent
  const groups = [
    { label: t('server_logs.category_active'), items: props.activeFiles },
    { label: t('server_logs.category_archive'), items: props.archiveFiles },
    { label: t('server_logs.category_crash_report'), items: crashReportFiles },
  ].filter((group) => group.items.length > 0)

  return (
    <div className="card-puffy shrink-0 space-y-3 p-3 sm:p-4">
      <div className="flex flex-wrap items-center gap-2.5">
        <select
          aria-label={t('server_logs.select_file_aria')}
          value={selectedLogId}
          onChange={(event) => props.onSelectLogId(event.target.value)}
          disabled={props.loadingFiles}
          className={`${FIELD} min-w-0 flex-1 basis-60 lg:max-w-2xl`}
        >
          {groups.map((group) => (
            <optgroup key={group.label} label={group.label}>
              {group.items.map((item) => <option key={item.id} value={item.id}>{formatLogOptionLabel(item, props.locale, props.timezone, t)}</option>)}
            </optgroup>
          ))}
        </select>
        {crashReportFiles.length > 0 && (
          <button type="button" onClick={props.onOpenLatestCrashReport} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
            <AlertTriangle size={17} aria-hidden="true" className="text-red-600 dark:text-red-300" />
            {t('server_logs.crash_reports_quick_btn', { count: crashReportFiles.length })}
          </button>
        )}
        <ActionMenu
          items={[
            { key: 'download', label: t(downloading ? 'server_logs.downloading' : 'server_logs.download_file'), icon: Download, onSelect: () => props.onDownloadLog(true), disabled: !selectedLogId || downloading },
            { key: 'raw', label: t('server_logs.download_raw_gz'), icon: FileArchive, onSelect: () => props.onDownloadLog(false), disabled: downloading, hidden: !selectedLogId.toLowerCase().endsWith('.gz') },
            { key: 'copy', label: t('server_logs.copy_visible'), icon: Copy, onSelect: props.onCopyLogs, disabled: !props.hasLines },
            { key: 'refresh', label: t('server_logs.refresh'), icon: RefreshCw, onSelect: props.onRefresh, disabled: busy },
          ]}
        />
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex min-w-0 flex-1 basis-60 items-center gap-2 lg:max-w-md">
          <label className="relative min-w-0 flex-1">
            <span className="sr-only">{t('server_logs.search_placeholder')}</span>
            <Search size={17} aria-hidden="true" className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500" />
            <input value={searchQuery} onChange={(event) => props.onChangeSearchQuery(event.target.value)} placeholder={t('server_logs.search_placeholder')} className={`${FIELD} w-full pl-10 pr-11`} />
            {searchQuery && (
              <button type="button" onClick={() => props.onChangeSearchQuery('')} aria-label={t('server_logs.clear_search')} className="absolute right-1 top-1/2 inline-flex min-h-9 min-w-9 -translate-y-1/2 items-center justify-center rounded-xl text-gray-500 dark:text-gray-300">
                <X size={17} aria-hidden="true" />
              </button>
            )}
          </label>
          {searchQuery && (
            <>
              <span aria-live="polite" className="whitespace-nowrap text-sm font-bold text-gray-600 dark:text-gray-300">
                {matchCount > 0 ? t('server_logs.match_count', { current: props.activeMatchIndex + 1, total: matchCount }) : t('server_logs.match_none')}
              </span>
              <button type="button" onClick={props.onPrevMatch} disabled={matchCount === 0} aria-label={t('server_logs.prev_match')} title={t('server_logs.prev_match')} className={ICON_BUTTON}><ChevronUp size={17} aria-hidden="true" /></button>
              <button type="button" onClick={props.onNextMatch} disabled={matchCount === 0} aria-label={t('server_logs.next_match')} title={t('server_logs.next_match')} className={ICON_BUTTON}><ChevronDown size={17} aria-hidden="true" /></button>
            </>
          )}
        </div>
        <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
          {t('server_logs.level_filter_label')}
          <select value={props.levelFilter} onChange={(event) => props.onChangeLevelFilter(event.target.value as LogFilterLevel)} className={FIELD}>
            {LEVELS.map((level) => <option key={level} value={level}>{t(`server_logs.levels.${level}`)} ({props.levelCounts[level] ?? 0})</option>)}
          </select>
        </label>
      </div>
      {props.regexError && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{t('server_logs.regex_error', { error: props.regexError })}</p>}

      <AdvancedSection contents={[t('server_logs.view_mode'), t('server_logs.word_wrap'), t('server_logs.mask_ip'), t('server_logs.tail_lines'), t('server_logs.use_regex_label')]}>
        <div className="grid gap-x-8 gap-y-4 md:grid-cols-2">
          <div className="space-y-1.5">
            <p className="text-base font-bold text-gray-800 dark:text-white">{t('server_logs.view_mode')}</p>
            <SegmentedTabs<LogViewMode>
              size="small"
              label={t('server_logs.view_mode')}
              value={props.viewMode}
              onChange={props.onChangeViewMode}
              options={[{ key: 'context', label: t('server_logs.mode_context') }, { key: 'filter', label: t('server_logs.mode_filter') }]}
            />
            <p className="text-sm text-gray-600 dark:text-gray-300">{t(`server_logs.mode_${props.viewMode}_hint`)}</p>
          </div>
          <label className="space-y-1.5">
            <span className="block text-base font-bold text-gray-800 dark:text-white">{t('server_logs.tail_lines')}</span>
            <select value={props.tailLines} disabled={props.loadingContent} onChange={(event) => props.onChangeTailLines(Number(event.target.value))} className={FIELD}>
              {SERVER_LOG_TAIL_OPTIONS.map((count) => <option key={count} value={count}>{count}</option>)}
            </select>
          </label>
          <Switch checked={props.wordWrap} onChange={props.onToggleWordWrap} label={t('server_logs.word_wrap')} />
          <Switch checked={props.maskIp} onChange={props.onToggleMaskIp} label={t('server_logs.mask_ip')} description={t('server_logs.mask_ip_hint')} />
          <Switch checked={props.caseSensitive} onChange={props.onToggleCaseSensitive} label={t('server_logs.case_sensitive_label')} />
          <Switch checked={props.useRegex} onChange={props.onToggleUseRegex} label={t('server_logs.use_regex_label')} description={t('server_logs.use_regex_desc')} />
        </div>
      </AdvancedSection>
    </div>
  )
}

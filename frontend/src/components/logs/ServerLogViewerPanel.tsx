'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Log content viewer panel displaying line numbers, light/dark severity coloring, regex match highlighting, truncation banner, and top-aligned scroll controls.
 * JA: 行番号、ライト・ダーク両対応の重要度別カラーリング、検索一致ハイライト、切り詰め案内バナー、および先頭揃えスクロール制御を備えたログ表示パネル。
 */

import { useEffect, useMemo, useRef } from 'react'
import { AlertCircle, ArrowDownToLine, ArrowUpToLine, Download, FileCode } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { redactLogIpAddresses, type LogFilterLevel, type LogViewMode } from '@/hooks/useServerLogs'
import {
  CONSOLE_HEADER_BG_CLS,
  CONSOLE_VIEWPORT_BG_CLS,
  LOG_LEVEL_BADGE_CLS,
  LOG_LEVEL_ROW_BG_CLS,
  getLogLineColorClass,
} from '@/lib/logClassifier'
import { cn, formatBytes } from '@/lib/utils'
import type { ServerLogContentResponse, ServerLogLineItem } from '@/types'

export interface ServerLogViewerPanelProps {
  t: (key: string, params?: Record<string, string | number>) => string
  logData: ServerLogContentResponse | null
  loading: boolean
  downloading: boolean
  displayedLines: ServerLogLineItem[]
  matchedLineNumbers: number[]
  activeMatchLineNumber: number | null
  scrollRequestSeq: number
  searchRegex: RegExp | null
  levelFilter: LogFilterLevel
  viewMode: LogViewMode
  wordWrap: boolean
  maskIp: boolean
  onDownloadLog: () => void
}

/**
 * EN: Render log line text with high-contrast highlighted regex search matches in both light and dark modes.
 * JA: ライト・ダーク両モードで視認性の高い検索一致ハイライトを適用してログ行テキストを描画する。
 */
function renderHighlightedText(text: string, regex: RegExp | null, isActiveLine: boolean) {
  if (!regex || !text) return text
  const parts: React.ReactNode[] = []
  const clone = new RegExp(regex.source, regex.flags.includes('g') ? regex.flags : `${regex.flags}g`)
  let lastIdx = 0
  let match: RegExpExecArray | null = null
  let safety = 0

  while ((match = clone.exec(text)) !== null && safety < 200) {
    safety += 1
    if (match[0].length === 0) {
      clone.lastIndex += 1
      continue
    }
    if (match.index > lastIdx) {
      parts.push(text.slice(lastIdx, match.index))
    }
    parts.push(
      <mark
        key={`${match.index}-${safety}`}
        className={cn(
          'rounded px-0.5 font-bold',
          isActiveLine
            ? 'bg-orange-300 text-black ring-1 ring-orange-400 dark:bg-orange-400 dark:text-gray-950 dark:ring-orange-300'
            : 'bg-yellow-200 text-black dark:bg-yellow-300/90 dark:text-gray-950',
        )}
      >
        {match[0]}
      </mark>,
    )
    lastIdx = match.index + match[0].length
  }

  if (lastIdx < text.length) {
    parts.push(text.slice(lastIdx))
  }
  return parts.length > 0 ? parts : text
}

export default function ServerLogViewerPanel({
  t,
  logData,
  loading,
  downloading,
  displayedLines,
  matchedLineNumbers,
  activeMatchLineNumber,
  scrollRequestSeq,
  searchRegex,
  levelFilter,
  viewMode,
  wordWrap,
  maskIp,
  onDownloadLog,
}: ServerLogViewerPanelProps) {
  const scrollContainerRef = useRef<HTMLDivElement | null>(null)
  const matchedSet = useMemo(() => new Set(matchedLineNumbers), [matchedLineNumbers])

  // EN: Scroll the log container so the target line is positioned at the very top of the viewport whenever level filter, match navigation, or view mode changes.
  // JA: レベル絞り込み選択時や上下矢印による一致行移動時に、対象の行がログ表示領域の最上部（先頭）に配置されるようスクロール位置を直接制御する。
  useEffect(() => {
    const rafId = requestAnimationFrame(() => {
      const container = scrollContainerRef.current
      if (!container) return

      if (activeMatchLineNumber != null) {
        const targetEl = container.querySelector<HTMLElement>(
          `[data-line-number="${activeMatchLineNumber}"]`,
        )
        if (targetEl) {
          const containerRect = container.getBoundingClientRect()
          const targetRect = targetEl.getBoundingClientRect()
          container.scrollTop += targetRect.top - containerRect.top
          return
        }
      }

      if (viewMode === 'filter' || levelFilter === 'ALL') {
        container.scrollTop = 0
      }
    })
    return () => cancelAnimationFrame(rafId)
  }, [activeMatchLineNumber, levelFilter, viewMode, scrollRequestSeq])

  const scrollToTop = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }

  const scrollToBottom = () => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollTo({
        top: scrollContainerRef.current.scrollHeight,
        behavior: 'smooth',
      })
    }
  }

  const displayName =
    logData?.log_id === '__memory_console__'
      ? t('server_logs.memory_console_name')
      : logData?.name || '—'

  return (
    <div className="space-y-3 lg:flex lg:min-h-0 lg:flex-1 lg:flex-col">
      {/* EN: Truncation warning banner shown when a large log file or archive is partially loaded.
          JA: 巨大ログまたは圧縮アーカイブの一部のみを切り詰めて表示している場合の案内バナー。 */}
      {logData?.truncated && (
        <div className="card-puffy flex shrink-0 flex-col justify-between gap-3 border-2 border-yellow-300/80 bg-pastel-yellow/35 p-4 dark:border-yellow-500/40 dark:bg-yellow-900/20 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-yellow-700 dark:text-yellow-300" />
            <div className="text-xs font-bold text-gray-800 dark:text-gray-200">
              <p>{t('server_logs.truncated_title', { shown: displayedLines.length, total: logData.total_lines })}</p>
              <p className="mt-0.5 font-semibold text-gray-600 dark:text-gray-300">{t('server_logs.truncated_desc')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onDownloadLog}
            disabled={downloading}
            className="btn-puffy flex shrink-0 items-center gap-1.5 self-start rounded-2xl px-4 py-2 text-xs font-bold text-gray-700 disabled:opacity-50 sm:self-center"
          >
            <Download size={13} />
            <span>{t('server_logs.download_full_btn')}</span>
          </button>
        </div>
      )}

      <div className="card-puffy flex flex-col overflow-hidden p-0 lg:min-h-0 lg:flex-1">
        {/* EN: Viewer header with metadata badges and top/bottom scroll controls matching ConsoleViewer surface tokens.
            JA: ConsoleViewer と同一のヘッダー配色トークンを用いたメタデータバッジおよび先頭・末尾スクロールバー。 */}
        <div className={cn('flex shrink-0 flex-wrap items-center justify-between gap-2 px-4 py-2.5', CONSOLE_HEADER_BG_CLS)}>
          <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-gray-600 dark:text-gray-300">
            <FileCode size={15} className="text-blue-500 dark:text-blue-400" />
            <span className="font-black text-gray-800 dark:text-white">{displayName}</span>
            {logData && (
              <>
                <span className="rounded-full bg-pastel-blue/35 px-2.5 py-0.5 text-[11px] font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-300">
                  {formatBytes(logData.size_bytes)}
                </span>
                {logData.encoding && (
                  <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-bold uppercase text-gray-600 dark:bg-dream-bg dark:text-gray-400">
                    {logData.encoding}
                  </span>
                )}
                <span className="text-[11px] text-gray-500 dark:text-gray-400">
                  {t('server_logs.lines_summary', { shown: displayedLines.length, total: logData.total_lines })}
                </span>
              </>
            )}
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={scrollToTop}
              disabled={displayedLines.length === 0}
              className="flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-600 shadow-sm transition-all hover:bg-pastel-blue/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300"
            >
              <ArrowUpToLine size={12} />
              <span>{t('server_logs.jump_top')}</span>
            </button>
            <button
              type="button"
              onClick={scrollToBottom}
              disabled={displayedLines.length === 0}
              className="flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-600 shadow-sm transition-all hover:bg-pastel-blue/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300"
            >
              <ArrowDownToLine size={12} />
              <span>{t('server_logs.jump_bottom')}</span>
            </button>
          </div>
        </div>

        {/* EN: Monospace log viewport with light/dark theme surface, line numbers, severity badges, and syntax coloring.
            JA: ライト・ダーク両テーマの背景、行番号、重要度バッジ、および構文カラーリングを備えた等幅フォントのログ表示領域。 */}
        {loading ? (
          <div className={cn('py-20 lg:flex lg:flex-1 lg:items-center lg:justify-center', CONSOLE_VIEWPORT_BG_CLS)}>
            <LoadingSpinner />
          </div>
        ) : displayedLines.length === 0 ? (
          <div className={cn('px-6 py-16 text-center font-mono text-sm text-gray-500 dark:text-gray-400 lg:flex lg:flex-1 lg:items-center lg:justify-center', CONSOLE_VIEWPORT_BG_CLS)}>
            {t('server_logs.empty_lines')}
          </div>
        ) : (
          <div
            ref={scrollContainerRef}
            className={cn(
              'relative min-h-[16rem] max-h-[calc(100dvh-22rem)] lg:min-h-0 lg:flex-1 lg:max-h-none overflow-y-auto overflow-x-auto overscroll-contain p-3 font-mono text-xs leading-relaxed sm:text-sm',
              CONSOLE_VIEWPORT_BG_CLS,
            )}
          >
            {displayedLines.map((line, idx) => {
              const isMatched = matchedSet.has(line.line_number)
              const isActiveMatch = activeMatchLineNumber === line.line_number
              const dimmedInContext =
                viewMode === 'context' &&
                levelFilter !== 'ALL' &&
                line.level !== levelFilter &&
                !isMatched
              const displayText = maskIp ? redactLogIpAddresses(line.raw) : line.raw

              return (
                <div
                  key={line.line_number}
                  data-log-item-index={idx}
                  data-line-number={line.line_number}
                  className={cn(
                    'flex items-start gap-2.5 rounded-lg px-2 py-0.5 transition-colors',
                    isActiveMatch
                      ? 'bg-yellow-50 ring-1 ring-amber-400/80 dark:bg-yellow-900/25 dark:ring-amber-400/70'
                      : isMatched
                        ? 'bg-sky-100/70 dark:bg-sky-500/15'
                        : LOG_LEVEL_ROW_BG_CLS[line.level],
                    dimmedInContext && 'opacity-45',
                  )}
                >
                  <span className="w-12 shrink-0 select-none text-right text-[11px] text-gray-400 dark:text-gray-500">
                    {line.line_number}
                  </span>
                  <span
                    className={cn(
                      'mt-0.5 w-12 shrink-0 select-none rounded border px-1 text-center text-[10px] font-bold leading-tight',
                      LOG_LEVEL_BADGE_CLS[line.level],
                    )}
                  >
                    {line.level}
                  </span>
                  <span
                    className={cn(
                      'min-w-0 flex-1',
                      wordWrap ? 'whitespace-pre-wrap break-all' : 'whitespace-pre',
                      getLogLineColorClass(displayText, line.level),
                    )}
                  >
                    {renderHighlightedText(displayText, searchRegex, isActiveMatch)}
                  </span>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

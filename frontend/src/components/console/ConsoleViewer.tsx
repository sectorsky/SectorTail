'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Real-time server console viewer with Level x Category AND filtering, regex search, ANSI styling toggle, and copy actions.
 * JA: レベル×カテゴリ AND フィルタ、正規表現検索、ANSI カラー表示切替、および表示行コピーを備えたリアルタイムコンソールビューア。
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowDownToLine, ArrowUpToLine, ChevronDown, ChevronUp, Copy, Palette, Regex, Search } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { stripAnsi } from '@/lib/ansiParser'
import {
  CONSOLE_HEADER_BG_CLS,
  CONSOLE_VIEWPORT_BG_CLS,
  getClassifier,
  getLogLineColorClass,
  matchesLevelAndCategory,
} from '@/lib/logClassifier'
import ConsoleFilter from './ConsoleFilter'
import { buildConsoleSearchRegex, ConsoleLineContent } from './consoleViewerHelpers'

const I18N_LINE_RE = /^(\[Sector-?Tail\])\s*\[i18n:([a-zA-Z0-9_.]+)((?:\?[^\]]*)?)\]$/

function parseI18nLine(line: string): { prefix: string; key: string; params: Record<string, string> } | null {
  const m = line.match(I18N_LINE_RE)
  if (!m) return null
  const safeDecode = (raw: string): string => {
    try { return decodeURIComponent(raw.replace(/\+/g, ' ')) } catch { return raw }
  }
  const params: Record<string, string> = {}
  const q = m[3] || ''
  if (q.startsWith('?')) {
    for (const pair of q.slice(1).split('&')) {
      const eq = pair.indexOf('=')
      if (eq > 0) params[safeDecode(pair.slice(0, eq))] = safeDecode(pair.slice(eq + 1))
    }
  }
  return { prefix: m[1], key: m[2], params }
}

interface Props {
  logs: string[]
  serverStopped: boolean
  connected: boolean
  serverType: string
}

export default function ConsoleViewer({ logs, serverStopped, connected, serverType }: Props) {
  const { t } = useI18n()
  const containerRef = useRef<HTMLDivElement>(null)
  const logsEndRef = useRef<HTMLDivElement>(null)
  const autoScroll = useRef(true)
  const lineRefs = useRef<(HTMLDivElement | null)[]>([])

  const [searchQuery, setSearchQuery] = useState('')
  const [useRegex, setUseRegex] = useState(false)
  const [showAnsiColors, setShowAnsiColors] = useState(true)
  const [matchIndices, setMatchIndices] = useState<number[]>([])
  const [currentMatchIdx, setCurrentMatchIdx] = useState(-1)
  const [selectedCategories, setSelectedCategories] = useState<string[]>([])

  const classifier = useMemo(() => getClassifier(serverType), [serverType])

  const filteredLogs = useMemo(() => {
    if (selectedCategories.length === 0) return logs
    return logs.filter((line) => {
      const cats = classifier.getCategories(stripAnsi(line))
      return matchesLevelAndCategory(cats, selectedCategories)
    })
  }, [logs, selectedCategories, classifier])

  const { regex: searchRegex, error: regexError } = useMemo(
    () => buildConsoleSearchRegex(searchQuery, useRegex),
    [searchQuery, useRegex],
  )

  const scrollToLine = (index: number) => {
    const el = lineRefs.current[index]
    const container = containerRef.current
    if (el && container) {
      autoScroll.current = false
      container.scrollTo({
        top: el.offsetTop - container.clientHeight / 2 + el.clientHeight / 2,
        behavior: 'smooth',
      })
    }
  }

  useEffect(() => {
    if (!searchRegex) {
      setMatchIndices([])
      setCurrentMatchIdx(-1)
      return
    }
    const indices = filteredLogs.reduce((acc, line, idx) => {
      searchRegex.lastIndex = 0
      if (searchRegex.test(stripAnsi(line))) acc.push(idx)
      return acc
    }, [] as number[])
    setMatchIndices(indices)
    if (indices.length > 0) {
      setCurrentMatchIdx(0)
      scrollToLine(indices[0])
    } else {
      setCurrentMatchIdx(-1)
    }
  }, [searchRegex, filteredLogs])

  useEffect(() => {
    if (autoScroll.current && logsEndRef.current && containerRef.current) {
      const container = containerRef.current
      container.scrollTop = container.scrollHeight - container.clientHeight
    }
  }, [filteredLogs.length])

  const nextMatch = () => {
    if (matchIndices.length === 0) return
    const nextIdx = (currentMatchIdx + 1) % matchIndices.length
    setCurrentMatchIdx(nextIdx)
    scrollToLine(matchIndices[nextIdx])
  }

  const prevMatch = () => {
    if (matchIndices.length === 0) return
    const prevIdx = (currentMatchIdx - 1 + matchIndices.length) % matchIndices.length
    setCurrentMatchIdx(prevIdx)
    scrollToLine(matchIndices[prevIdx])
  }

  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const el = e.currentTarget
    autoScroll.current = el.scrollHeight - el.scrollTop - el.clientHeight < 50
  }

  const copyVisibleLogs = async () => {
    if (filteredLogs.length === 0) return
    try {
      await navigator.clipboard.writeText(filteredLogs.map((l) => stripAnsi(l)).join('\n'))
      toast.success(t('common.copied'))
    } catch {
      toast.error(t('common.copy_failed'))
    }
  }

  return (
    <div className="card-puffy relative flex flex-col overflow-hidden p-0 lg:min-h-0 lg:flex-1">
      <div className={`flex shrink-0 flex-wrap items-center gap-2 p-3 ${CONSOLE_HEADER_BG_CLS}`}>
        <ConsoleFilter serverType={serverType} selectedCategories={selectedCategories} onChange={setSelectedCategories} />
        <div className="flex min-w-[200px] flex-1 items-center gap-2 rounded-xl border border-pastel-blue/30 bg-white px-3 py-1.5 lg:max-w-md dark:border-gray-700 dark:bg-gray-900">
          <Search size={14} className="shrink-0 text-gray-400" />
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t('console.search_placeholder')}
            className="w-full border-none bg-transparent text-sm text-gray-700 focus:outline-none dark:text-gray-200"
          />
          {matchIndices.length > 0 && (
            <span className="whitespace-nowrap text-xs text-gray-400">
              {currentMatchIdx + 1} / {matchIndices.length}
            </span>
          )}
          {searchQuery && !regexError && matchIndices.length === 0 && (
            <span className="whitespace-nowrap text-xs text-gray-400">{t('console.search_no_results')}</span>
          )}
        </div>

        <div className="flex items-center gap-1 lg:ml-auto">
          <button
            type="button"
            aria-pressed={useRegex}
            onClick={() => setUseRegex((v) => !v)}
            title={t('console.regex_toggle')}
            className={`rounded-lg border px-2 py-1.5 text-xs font-bold transition-colors ${
              useRegex
                ? 'border-purple-400 bg-pastel-purple/40 text-purple-900 dark:border-dream-neon-purple dark:bg-dream-neon-purple/25 dark:text-white'
                : 'border-pastel-blue/30 bg-white text-gray-500 hover:bg-pastel-blue/15 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-300'
            }`}
          >
            <Regex size={14} />
          </button>
          <button
            type="button"
            aria-pressed={showAnsiColors}
            onClick={() => setShowAnsiColors((v) => !v)}
            title={t('console.ansi_toggle')}
            className={`rounded-lg border px-2 py-1.5 text-xs font-bold transition-colors ${
              showAnsiColors
                ? 'border-pastel-blue bg-pastel-blue/30 text-blue-900 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                : 'border-pastel-blue/30 bg-white text-gray-500 hover:bg-pastel-blue/15 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-300'
            }`}
          >
            <Palette size={14} />
          </button>
          <button
            type="button"
            disabled={filteredLogs.length === 0}
            onClick={() => void copyVisibleLogs()}
            title={t('console.copy_visible')}
            className="rounded-lg border border-pastel-blue/30 bg-white p-1.5 text-gray-600 transition-colors hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-300"
          >
            <Copy size={14} />
          </button>
          <button type="button" onClick={prevMatch} disabled={matchIndices.length === 0} className="rounded-lg border border-pastel-blue/30 bg-white p-1.5 transition-colors hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-gray-700 dark:bg-gray-800" title={t('console.search_prev')} aria-label={t('console.search_prev')}>
            <ChevronUp size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
          <button type="button" onClick={nextMatch} disabled={matchIndices.length === 0} className="rounded-lg border border-pastel-blue/30 bg-white p-1.5 transition-colors hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-gray-700 dark:bg-gray-800" title={t('console.search_next')} aria-label={t('console.search_next')}>
            <ChevronDown size={16} className="text-gray-600 dark:text-gray-300" />
          </button>
        </div>
      </div>

      {regexError && (
        <div className="border-b border-red-200 bg-red-50 px-3 py-1 text-xs font-bold text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-300">
          {t('console.regex_error', { error: regexError })}
        </div>
      )}

      <div
        ref={containerRef}
        onScroll={handleScroll}
        className={`relative min-h-[16rem] max-h-[calc(100dvh-22rem)] overflow-y-auto overscroll-contain p-4 font-mono text-sm lg:min-h-0 lg:flex-1 lg:max-h-none ${CONSOLE_VIEWPORT_BG_CLS}`}
      >
        {serverStopped && filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-400">{t('console.server_offline_hint')}</p>
        ) : filteredLogs.length === 0 ? (
          <p className="text-gray-500 dark:text-gray-400">
            {connected ? t('console.no_logs_connected') : t('console.no_logs_connecting')}
          </p>
        ) : (
          filteredLogs.map((rawLine, i) => {
            const isCurrentMatch = matchIndices[currentMatchIdx] === i
            let line = rawLine
            const parsed = parseI18nLine(rawLine)
            if (parsed) {
              const translated = t(parsed.key, parsed.params)
              if (translated && translated !== parsed.key) {
                line = `${parsed.prefix} [!] ${translated}`
              }
            }
            const cleanLine = stripAnsi(line)
            return (
              <div
                key={i}
                ref={(el) => { lineRefs.current[i] = el }}
                className={`whitespace-pre-wrap break-all leading-relaxed ${getLogLineColorClass(cleanLine)} ${
                  isCurrentMatch ? 'bg-yellow-50 dark:bg-yellow-900/20' : ''
                }`}
              >
                <ConsoleLineContent
                  line={line}
                  showAnsiColors={showAnsiColors}
                  searchRegex={searchRegex}
                  isCurrentMatch={isCurrentMatch}
                />
              </div>
            )
          })
        )}
        <div ref={logsEndRef} />
      </div>

      <div className="absolute bottom-6 right-6 flex flex-col gap-2">
        <button
          type="button"
          onClick={() => { autoScroll.current = false; if (containerRef.current) containerRef.current.scrollTop = 0 }}
          className="rounded-full border border-pastel-blue/30 bg-white p-2 text-gray-500 shadow-puffy transition-colors hover:text-blue-500 dark:border-gray-700 dark:bg-gray-800"
          title={t('console.jump_top')}
          aria-label={t('console.jump_top')}
        >
          <ArrowUpToLine size={18} />
        </button>
        <button
          type="button"
          onClick={() => {
            autoScroll.current = true
            if (containerRef.current) containerRef.current.scrollTop = containerRef.current.scrollHeight - containerRef.current.clientHeight
          }}
          className="rounded-full border border-pastel-blue/30 bg-white p-2 text-gray-500 shadow-puffy transition-colors hover:text-blue-500 dark:border-gray-700 dark:bg-gray-800"
          title={t('console.jump_bottom')}
          aria-label={t('console.jump_bottom')}
        >
          <ArrowDownToLine size={18} />
        </button>
      </div>
    </div>
  )
}

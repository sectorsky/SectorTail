'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server log archive selection, decompression fetch, level filtering, regex search, top-aligned context jumping, and IP masking.
 * JA: サーバー過去ログ・クラッシュレポートの選択、展開取得、レベル絞り込み、正規表現検索、先頭揃えジャンプ、およびIPマスクを制御するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import { downloadServerLogFile, getServerLogContent, getServerLogFiles } from '@/lib/api'
import { redactLogIpAddresses } from '@/lib/logIpRedactor'
import { extractErrorMessage } from '@/lib/utils'
import type {
  ServerLogContentResponse,
  ServerLogFileItem,
  ServerLogLevel,
  ServerLogLineItem,
} from '@/types'

export { redactLogIpAddresses }
export type LogFilterLevel = 'ALL' | 'INFO' | 'WARN' | 'ERROR' | 'DEBUG' | 'OTHER'
export type LogViewMode = 'context' | 'filter'
export const SERVER_LOG_TAIL_OPTIONS = [1000, 5000, 10000, 15000] as const

const STACK_CONTINUATION_RE =
  /^(?:\s+at\s+\S+|\s*\.\.\.\s+\d+\s+more\b|Caused by:\s+|Suppressed:\s+|(?:java|javax|sun|jdk|net\.minecraft|org\.bukkit|io\.papermc|cpw\.mods|net\.minecraftforge|net\.neoforged|net\.fabricmc)\.[A-Za-z0-9_.$]+(?:Exception|Error|Throwable)\b)/

/**
 * EN: Build structured lines from raw content if backend lines array is omitted, preserving stack trace level inheritance.
 * JA: バックエンド応答の lines 配列が省略されている場合に生テキストから構造化行を生成し、スタックトレースのレベル継承を維持する。
 */
function ensureStructuredLines(data: ServerLogContentResponse | null): ServerLogLineItem[] {
  if (!data) return []
  if (Array.isArray(data.lines) && data.lines.length > 0) return data.lines
  if (!data.content) return []
  const rawLines = data.content.split(/\r?\n/)
  const result: ServerLogLineItem[] = []
  let inheritable: ServerLogLevel | null = null

  for (let i = 0; i < rawLines.length; i += 1) {
    const raw = rawLines[i]
    let level: ServerLogLevel = 'OTHER'
    if (/\b(?:ERROR|FATAL|SEVERE)\b|---- Minecraft Crash Report ----|^Exception in thread\b/i.test(raw)) {
      level = 'ERROR'
      inheritable = 'ERROR'
    } else if (/\bWARN(?:ING)?\b/i.test(raw)) {
      level = 'WARN'
      inheritable = 'WARN'
    } else if (/\b(?:DEBUG|TRACE)\b/i.test(raw)) {
      level = 'DEBUG'
      inheritable = null
    } else if (/\bINFO\b/i.test(raw)) {
      level = 'INFO'
      inheritable = null
    } else if (inheritable && STACK_CONTINUATION_RE.test(raw)) {
      level = inheritable
    } else if (raw.trim() === '') {
      inheritable = null
    }
    result.push({ line_number: i + 1, raw, level })
  }
  return result
}

interface UseServerLogsParams {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
  /** EN: Log selected first when it exists. / JA: 存在する場合に最初に選択するログ。 */
  requestedLogId?: string
}

/**
 * EN: Provide state and actions for the server log archive and crash report viewer page.
 * JA: サーバーログ・クラッシュレポート閲覧画面向けのステートおよび操作関数群を提供する。
 */
export function useServerLogs({ serverId, t, requestedLogId = '' }: UseServerLogsParams) {
  const [files, setFiles] = useState<ServerLogFileItem[]>([])
  const [selectedLogId, setSelectedLogId] = useState<string>('')
  const [logData, setLogData] = useState<ServerLogContentResponse | null>(null)
  const [loadingFiles, setLoadingFiles] = useState<boolean>(true)
  const [loadingContent, setLoadingContent] = useState<boolean>(false)
  const [downloading, setDownloading] = useState<boolean>(false)

  const [levelFilter, setLevelFilterState] = useState<LogFilterLevel>('ALL')
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [caseSensitive, setCaseSensitive] = useState<boolean>(false)
  const [useRegex, setUseRegex] = useState<boolean>(false)
  const [viewMode, setViewModeState] = useState<LogViewMode>('context')
  const [wordWrap, setWordWrap] = useState<boolean>(true)
  const [maskIp, setMaskIp] = useState<boolean>(false)
  const [tailLines, setTailLines] = useState<number>(5000)
  const [activeMatchIndex, setActiveMatchIndex] = useState<number>(0)
  const [scrollRequestSeq, setScrollRequestSeq] = useState<number>(0)

  const loadFiles = useCallback(
    async (preserveSelection = false) => {
      setLoadingFiles(true)
      try {
        const res = await getServerLogFiles(serverId)
        const list = res.data.files ?? []
        setFiles(list)
        setSelectedLogId((prev) => {
          if (preserveSelection && prev && list.some((item) => item.id === prev)) return prev
          if (requestedLogId && list.some((item) => item.id === requestedLogId)) return requestedLogId
          return res.data.default_log_id || list[0]?.id || ''
        })
      } catch (err: any) {
        toast.error(extractErrorMessage(err, t('server_logs.fetch_files_error'), t))
      } finally {
        setLoadingFiles(false)
      }
    },
    [requestedLogId, serverId, t],
  )

  const loadContent = useCallback(
    async (logId: string, lines = tailLines) => {
      if (!logId) {
        setLogData(null)
        return
      }
      setLoadingContent(true)
      try {
        const res = await getServerLogContent(serverId, logId, lines)
        setLogData(res.data)
        setActiveMatchIndex(0)
      } catch (err: any) {
        toast.error(extractErrorMessage(err, t('server_logs.fetch_content_error'), t))
      } finally {
        setLoadingContent(false)
      }
    },
    [serverId, tailLines, t],
  )

  useEffect(() => {
    void loadFiles(false)
  }, [loadFiles])

  useEffect(() => {
    if (selectedLogId) void loadContent(selectedLogId, tailLines)
    else setLogData(null)
  }, [selectedLogId, tailLines, loadContent])

  const refreshCurrent = useCallback(async () => {
    await loadFiles(true)
    if (selectedLogId) await loadContent(selectedLogId, tailLines)
  }, [loadFiles, loadContent, selectedLogId, tailLines])

  const activeFiles = useMemo(() => files.filter((f) => f.category === 'active'), [files])
  const archiveFiles = useMemo(() => files.filter((f) => f.category === 'archive'), [files])
  const crashReportFiles = useMemo(() => files.filter((f) => f.category === 'crash_report'), [files])
  const allLines = useMemo(() => ensureStructuredLines(logData), [logData])

  const levelCounts = useMemo(() => {
    const counts = { ALL: allLines.length, INFO: 0, WARN: 0, ERROR: 0, DEBUG: 0, OTHER: 0 }
    for (const line of allLines) counts[line.level] = (counts[line.level] ?? 0) + 1
    return counts
  }, [allLines])

  const { searchRegex, regexError } = useMemo(() => {
    const q = searchQuery.trim()
    if (!q) return { searchRegex: null as RegExp | null, regexError: null as string | null }
    const flags = caseSensitive ? 'g' : 'gi'
    try {
      const pattern = useRegex ? q : q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
      return { searchRegex: new RegExp(pattern, flags), regexError: null }
    } catch (err: any) {
      return { searchRegex: null, regexError: err?.message || 'Invalid pattern' }
    }
  }, [searchQuery, caseSensitive, useRegex])

  const matchesSearch = useCallback(
    (rawText: string): boolean => {
      if (!searchRegex) return true
      const target = maskIp ? redactLogIpAddresses(rawText) : rawText
      searchRegex.lastIndex = 0
      return searchRegex.test(target)
    },
    [searchRegex, maskIp],
  )

  const matchesLevel = useCallback(
    (line: ServerLogLineItem): boolean => (levelFilter === 'ALL' ? true : line.level === levelFilter),
    [levelFilter],
  )

  // EN: In filter mode, extract only matching lines; in context mode, keep all lines so surrounding logs remain visible.
  // JA: filter モードでは条件一致行のみを抽出し、context モードでは前後の文脈を確認できるよう全行を維持する。
  const displayedLines = useMemo(() => {
    if (viewMode === 'filter') return allLines.filter((line) => matchesLevel(line) && matchesSearch(line.raw))
    return allLines
  }, [allLines, viewMode, matchesLevel, matchesSearch])

  // EN: Line numbers that match the active search query or selected severity level filter.
  // JA: 検索クエリまたは選択中のログレベル絞り込み条件に一致する行番号リスト。
  const matchedLineNumbers = useMemo(() => {
    const hasSearch = Boolean(searchRegex)
    const hasLevel = levelFilter !== 'ALL'
    if (!hasSearch && !hasLevel) return []
    const nums: number[] = []
    for (const line of displayedLines) {
      if (matchesLevel(line) && (hasSearch ? matchesSearch(line.raw) : true)) nums.push(line.line_number)
    }
    return nums
  }, [displayedLines, searchRegex, levelFilter, matchesLevel, matchesSearch])

  useEffect(() => {
    setActiveMatchIndex(0)
    setScrollRequestSeq((seq) => seq + 1)
  }, [searchQuery, caseSensitive, useRegex, levelFilter, viewMode, selectedLogId])

  const setLevelFilter = useCallback((nextLevel: LogFilterLevel) => {
    setLevelFilterState(nextLevel)
    setActiveMatchIndex(0)
    setScrollRequestSeq((seq) => seq + 1)
  }, [])

  const setViewMode = useCallback((nextMode: LogViewMode) => {
    setViewModeState(nextMode)
    setActiveMatchIndex(0)
    setScrollRequestSeq((seq) => seq + 1)
  }, [])

  const activeMatchLineNumber =
    matchedLineNumbers.length > 0
      ? matchedLineNumbers[Math.min(activeMatchIndex, matchedLineNumbers.length - 1)]
      : null

  const nextMatch = useCallback(() => {
    if (matchedLineNumbers.length > 0) {
      setActiveMatchIndex((prev) => (prev + 1) % matchedLineNumbers.length)
      setScrollRequestSeq((seq) => seq + 1)
    }
  }, [matchedLineNumbers.length])

  const prevMatch = useCallback(() => {
    if (matchedLineNumbers.length > 0) {
      setActiveMatchIndex((prev) => (prev - 1 + matchedLineNumbers.length) % matchedLineNumbers.length)
      setScrollRequestSeq((seq) => seq + 1)
    }
  }, [matchedLineNumbers.length])

  const openLatestCrashReport = useCallback(() => {
    if (crashReportFiles.length > 0) setSelectedLogId(crashReportFiles[0].id)
  }, [crashReportFiles])

  const copyVisibleLogs = useCallback(async () => {
    if (displayedLines.length === 0) return
    const text = displayedLines.map((l) => (maskIp ? redactLogIpAddresses(l.raw) : l.raw)).join('\n')
    try {
      await navigator.clipboard.writeText(text)
      toast.success(t('server_logs.copied_toast', { count: displayedLines.length }))
    } catch {
      toast.error(t('server_logs.copy_error'))
    }
  }, [displayedLines, maskIp, t])

  const handleDownload = useCallback(async (decompress = true) => {
    if (!selectedLogId || downloading) return
    setDownloading(true)
    try {
      const res = await downloadServerLogFile(serverId, selectedLogId, decompress, maskIp)
      const isRawGz = selectedLogId.toLowerCase().endsWith('.gz') && !decompress
      const blob = new Blob([res.data], { type: isRawGz ? 'application/gzip' : 'text/plain;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      const base = selectedLogId.replace(/^.*\//, '') || 'server.log'
      const cleanName = isRawGz ? base : base.replace(/\.gz$/i, '')
      a.href = url
      a.download = cleanName === '__memory_console__' ? `console-${serverId}.log` : cleanName
      a.click()
      URL.revokeObjectURL(url)
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('server_logs.download_error'), t))
    } finally {
      setDownloading(false)
    }
  }, [serverId, selectedLogId, downloading, maskIp, t])

  return {
    files, activeFiles, archiveFiles, crashReportFiles, selectedLogId, setSelectedLogId,
    logData, loadingFiles, loadingContent, downloading, levelFilter, setLevelFilter, levelCounts,
    searchQuery, setSearchQuery, caseSensitive, setCaseSensitive, useRegex, setUseRegex,
    regexError, searchRegex, viewMode, setViewMode, wordWrap, setWordWrap, maskIp, setMaskIp,
    tailLines, setTailLines,
    displayedLines, matchedLineNumbers, activeMatchIndex, activeMatchLineNumber, scrollRequestSeq,
    nextMatch, prevMatch, refreshCurrent, openLatestCrashReport, copyVisibleLogs, handleDownload,
  }
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing system log listing, category filtering, live/ZIP archive tail inspection, downloads, and settings.
 * JA: システムログの一覧取得、カテゴリ絞り込み、通常/ZIP アーカイブ末尾プレビュー、ダウンロード、および設定管理を担うカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import {
  adminLogsApi,
  type AdminLogArchiveEntry,
  type AdminLogFileItem,
  type AdminLogSettings,
  type AdminLogTailResponse,
} from '@/lib/api'

import { getStatedLogLevel } from '@/lib/logClassifier'

export const ADMIN_LOG_CATEGORIES = ['all', 'app', 'client', 'tasks', 'audit', 'server', 'instances', 'archive'] as const
export type LogCategoryFilter = (typeof ADMIN_LOG_CATEGORIES)[number]
export type AdminLogSeverityFilter = 'ALL' | 'ERROR' | 'WARN' | 'INFO' | 'DEBUG'
export const AUTO_REFRESH_OPTIONS = [0, 5000, 15000, 30000] as const

export interface FilteredLogLine {
  lineNumber: number
  line: string
}

export function matchesAdminLogLevel(line: string, level: AdminLogSeverityFilter): boolean {
  if (level === 'ALL') return true
  const stated = getStatedLogLevel(line)
  if (stated) return stated === level
  if (level === 'ERROR') return /\b(?:ERROR|FATAL|SEVERE|CRITICAL)\b|\[(?:ERROR|FATAL|SEVERE)\]/i.test(line)
  if (level === 'WARN') return /\bWARN(?:ING)?\b|\[WARN(?:ING)?\]/i.test(line)
  if (level === 'INFO') return /\bINFO\b|\[INFO\]/i.test(line)
  return /\b(?:DEBUG|TRACE)\b|\[(?:DEBUG|TRACE)\]/i.test(line)
}

/**
 * EN: Trigger browser file download cleanly and revoke the temporary object URL afterward.
 * JA: Blob レスポンスから一時ダウンロードリンクを生成して保存を実行し、URL を解放する。
 */
function triggerBlobDownload(blob: Blob, downloadName: string): void {
  const url = URL.createObjectURL(blob)
  try {
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = downloadName
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
  } finally {
    URL.revokeObjectURL(url)
  }
}

export function useAdminLogs(t: (key: string, params?: Record<string, string | number>) => string) {
  const [category, setCategory] = useState<LogCategoryFilter>('all')
  const [files, setFiles] = useState<AdminLogFileItem[]>([])
  const [loadingList, setLoadingList] = useState(true)

  const [selectedFile, setSelectedFile] = useState<AdminLogFileItem | null>(null)
  const [archiveEntries, setArchiveEntries] = useState<AdminLogArchiveEntry[]>([])
  const [selectedArchiveEntry, setSelectedArchiveEntry] = useState<string | null>(null)
  const [lineLimit, setLineLimit] = useState(200)
  const [tailData, setTailData] = useState<AdminLogTailResponse | null>(null)
  const [loadingTail, setLoadingTail] = useState(false)

  const [downloadingZip, setDownloadingZip] = useState(false)
  const [downloadingFile, setDownloadingFile] = useState<string | null>(null)

  const [settings, setSettings] = useState<AdminLogSettings | null>(null)
  const [showSettingsModal, setShowSettingsModal] = useState(false)
  const [autoRefreshMs, setAutoRefreshMs] = useState<number>(0)
  const [searchQuery, setSearchQuery] = useState('')
  const [levelFilter, setLevelFilter] = useState<AdminLogSeverityFilter>('ALL')

  const loadFiles = useCallback(async (cat: LogCategoryFilter) => {
    setLoadingList(true)
    try {
      const res = await adminLogsApi.list(cat === 'all' ? undefined : cat)
      setFiles(res.data?.files ?? [])
    } catch {
      toast.error(t('admin_logs.load_failed'))
    } finally {
      setLoadingList(false)
    }
  }, [t])

  const loadTail = useCallback(async (
    file: AdminLogFileItem,
    lines: number,
    entryOverride?: string | null,
    silent = false,
  ) => {
    if (!silent) setLoadingTail(true)
    const isZip = file.filename.toLowerCase().endsWith('.zip')
    try {
      if (isZip) {
        const res = await adminLogsApi.archiveTail(file.filename, {
          entry: entryOverride ?? undefined,
          lines,
        })
        setArchiveEntries(res.data.entries ?? [])
        setSelectedArchiveEntry(res.data.entry ?? null)
        setTailData(res.data)
      } else {
        setArchiveEntries([])
        setSelectedArchiveEntry(null)
        const res = await adminLogsApi.tail(file.filename, lines)
        setTailData(res.data)
      }
    } catch {
      if (!silent) {
        setTailData(null)
        if (isZip) {
          setArchiveEntries([])
          setSelectedArchiveEntry(null)
          toast.error(t('admin_logs.archive_tail_failed'))
        } else {
          toast.error(t('admin_logs.tail_failed'))
        }
      }
    } finally {
      if (!silent) setLoadingTail(false)
    }
  }, [t])

  useEffect(() => {
    if (autoRefreshMs <= 0 || !selectedFile) return
    const timer = window.setInterval(() => {
      void loadTail(selectedFile, lineLimit, selectedArchiveEntry, true)
    }, autoRefreshMs)
    return () => window.clearInterval(timer)
  }, [autoRefreshMs, lineLimit, loadTail, selectedArchiveEntry, selectedFile])

  useEffect(() => {
    void loadFiles(category)
  }, [category, loadFiles])

  useEffect(() => {
    adminLogsApi
      .getSettings()
      .then((res) => setSettings(res.data))
      .catch(() => {})
  }, [])

  function selectPreview(file: AdminLogFileItem) {
    setSelectedFile(file)
    setArchiveEntries([])
    setSelectedArchiveEntry(null)
    void loadTail(file, lineLimit)
  }

  function selectArchiveEntry(entryName: string) {
    if (!selectedFile) return
    setSelectedArchiveEntry(entryName)
    void loadTail(selectedFile, lineLimit, entryName)
  }

  function changeLineLimit(nextLines: number) {
    setLineLimit(nextLines)
    if (selectedFile) {
      void loadTail(selectedFile, nextLines, selectedArchiveEntry)
    }
  }

  async function downloadFile(filename: string) {
    setDownloadingFile(filename)
    try {
      const isZip = filename.toLowerCase().endsWith('.zip')
      const res = await adminLogsApi.download(isZip ? { filename } : { format: 'raw', filename })
      const baseName = filename.split('/').pop() || (isZip ? 'system-logs.zip' : 'system.log')
      triggerBlobDownload(res.data, baseName)
    } catch {
      toast.error(t('admin_logs.download_failed'))
    } finally {
      setDownloadingFile(null)
    }
  }

  async function downloadArchiveEntry(filename: string, entryName: string) {
    setDownloadingFile(filename)
    try {
      const res = await adminLogsApi.downloadArchiveEntry(filename, entryName)
      const baseName = entryName.split('/').pop() || 'archived.log'
      triggerBlobDownload(res.data, baseName)
    } catch {
      toast.error(t('admin_logs.download_failed'))
    } finally {
      setDownloadingFile(null)
    }
  }

  async function downloadZip() {
    setDownloadingZip(true)
    try {
      const res = await adminLogsApi.download({ format: 'zip', max_files: 15 })
      triggerBlobDownload(res.data, 'sectortail-system-logs.zip')
    } catch {
      toast.error(t('admin_logs.download_failed'))
    } finally {
      setDownloadingZip(false)
    }
  }

  async function openSettingsModal() {
    if (!settings) {
      try {
        const res = await adminLogsApi.getSettings()
        setSettings(res.data)
      } catch {
        toast.error(t('admin_logs.load_failed'))
        return
      }
    }
    setShowSettingsModal(true)
  }

  const filteredLines = useMemo<FilteredLogLine[]>(() => {
    const rawLines = tailData?.lines ?? []
    const needle = searchQuery.trim().toLowerCase()
    const out: FilteredLogLine[] = []
    for (let i = 0; i < rawLines.length; i += 1) {
      const line = rawLines[i]
      if (!matchesAdminLogLevel(line, levelFilter)) continue
      if (needle && !line.toLowerCase().includes(needle)) continue
      out.push({ lineNumber: i + 1, line })
    }
    return out
  }, [levelFilter, searchQuery, tailData?.lines])

  async function copyVisibleLines() {
    if (filteredLines.length === 0) return
    try {
      await navigator.clipboard.writeText(filteredLines.map((l) => l.line).join('\n'))
      toast.success(t('common.copied'))
    } catch {
      toast.error(t('common.copy_failed'))
    }
  }

  return {
    category,
    setCategory,
    files,
    loadingList,
    selectedFile,
    archiveEntries,
    selectedArchiveEntry,
    lineLimit,
    tailData,
    filteredLines,
    loadingTail,
    downloadingZip,
    downloadingFile,
    settings,
    setSettings,
    showSettingsModal,
    setShowSettingsModal,
    autoRefreshMs,
    setAutoRefreshMs,
    searchQuery,
    setSearchQuery,
    levelFilter,
    setLevelFilter,
    loadFiles,
    loadTail,
    selectPreview,
    selectArchiveEntry,
    changeLineLimit,
    downloadFile,
    downloadArchiveEntry,
    downloadZip,
    openSettingsModal,
    copyVisibleLines,
  }
}

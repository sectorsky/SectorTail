'use client'

/**
 * EN: Custom hook managing administrator system log state, filtering, live tail fetching, ZIP/raw downloads, and log settings.
 * JA: 管理者用システムログの一覧取得、カテゴリ絞り込み、末尾ライブ取得、ダウンロード、および設定管理を担うカスタムフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import {
  adminLogsApi,
  type AdminLogFileItem,
  type AdminLogSettings,
  type AdminLogTailResponse,
} from '@/lib/api'

export const ADMIN_LOG_CATEGORIES = ['all', 'app', 'client', 'tasks', 'audit', 'instances', 'archive'] as const
export type LogCategoryFilter = (typeof ADMIN_LOG_CATEGORIES)[number]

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
  const [lineLimit, setLineLimit] = useState(200)
  const [tailData, setTailData] = useState<AdminLogTailResponse | null>(null)
  const [loadingTail, setLoadingTail] = useState(false)

  const [downloadingZip, setDownloadingZip] = useState(false)
  const [downloadingFile, setDownloadingFile] = useState<string | null>(null)

  const [settings, setSettings] = useState<AdminLogSettings | null>(null)
  const [showSettingsModal, setShowSettingsModal] = useState(false)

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

  const loadTail = useCallback(async (file: AdminLogFileItem, lines: number) => {
    if (file.filename.endsWith('.zip')) return
    setLoadingTail(true)
    try {
      const res = await adminLogsApi.tail(file.filename, lines)
      setTailData(res.data)
    } catch {
      setTailData(null)
      toast.error(t('admin_logs.tail_failed'))
    } finally {
      setLoadingTail(false)
    }
  }, [t])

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
    void loadTail(file, lineLimit)
  }

  function changeLineLimit(nextLines: number) {
    setLineLimit(nextLines)
    if (selectedFile) {
      void loadTail(selectedFile, nextLines)
    }
  }

  async function downloadFile(filename: string) {
    setDownloadingFile(filename)
    try {
      const res = await adminLogsApi.download({ format: 'raw', filename })
      const baseName = filename.split('/').pop() || 'system.log'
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

  return {
    category,
    setCategory,
    files,
    loadingList,
    selectedFile,
    lineLimit,
    tailData,
    loadingTail,
    downloadingZip,
    downloadingFile,
    settings,
    setSettings,
    showSettingsModal,
    setShowSettingsModal,
    loadFiles,
    loadTail,
    selectPreview,
    changeLineLimit,
    downloadFile,
    downloadZip,
    openSettingsModal,
  }
}

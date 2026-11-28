// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing installed Java runtimes, version/platform checks, 1-click installs, and async polling.
 * JA: 導入済み Java ランタイム、必要バージョン判定、ワンクリック導入、および進捗監視を管理するフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import api, { javaApi, serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export type JavaServerUsage = {
  id: string
  name: string
  status?: string
}

export type JavaRuntime = {
  version?: string
  major?: number
  path?: string
  vendor?: string
  arch?: string
  installed?: boolean
  server_count?: number
  servers?: JavaServerUsage[]
}

export type SystemInfo = {
  os?: string
  is_termux?: boolean
}

export type JavaDownloadTask = {
  id: string
  progress: number
  status: 'running' | 'done' | 'error'
  detail?: string
}

export function useJavaManager(t: (key: string, params?: Record<string, string | number>) => string) {
  const [javas, setJavas] = useState<JavaRuntime[]>([])
  const [loading, setLoading] = useState(true)
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null)
  const [mcVersion, setMcVersion] = useState('1.21.4')
  const [serverType, setServerType] = useState('')
  const [isCustomMcVersion, setIsCustomMcVersion] = useState(false)
  const [requiredMajor, setRequiredMajor] = useState<number | null>(null)
  const [requiredLoading, setRequiredLoading] = useState(false)
  const [downloadVersion, setDownloadVersion] = useState('25')
  const [isCustomDownloadVersion, setIsCustomDownloadVersion] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [activeTask, setActiveTask] = useState<JavaDownloadTask | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<JavaRuntime | null>(null)
  const [deletingVersion, setDeletingVersion] = useState<string | null>(null)

  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'

  const loadInstalled = useCallback(async () => {
    setLoading(true)
    try {
      const response = await javaApi.installed()
      setJavas(response.data.javas ?? [])
    } catch (error) {
      toast.error(extractErrorMessage(error, t('java.error.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void loadInstalled()
    serverApi
      .systemInfo()
      .then((response) => setSystemInfo(response.data))
      .catch(() => setSystemInfo(null))
  }, [loadInstalled])

  // EN: Poll active JDK download background task until completion and reload the runtime list.
  // JA: 実行中の Java インストールタスクが完了・失敗するまで進捗を監視し、完了後に一覧を再取得する。
  useEffect(() => {
    if (!activeTask || activeTask.status !== 'running') return
    let cancelled = false

    const pollTask = async () => {
      try {
        const res = await api.get('/tasks/')
        if (cancelled) return
        const found = (res.data.tasks ?? []).find((item: JavaDownloadTask) => item.id === activeTask.id)
        if (!found) return
        setActiveTask(found)
        if (found.status === 'done') {
          setDownloading(false)
          await loadInstalled()
        } else if (found.status === 'error') {
          setDownloading(false)
          toast.error(t('java.error.download_failed'))
        }
      } catch {
        // EN: Ignore transient network polling errors while background task runs.
        // JA: バックグラウンドダウンロード進捗監視中の一時的な通信失敗は無視する。
      }
    }

    const timer = setInterval(() => { void pollTask() }, 1000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [activeTask, loadInstalled, t])

  const requestDelete = (item: JavaRuntime) => {
    if (!item.version) return
    if (item.server_count && item.server_count > 0) {
      toast.error(t('java.delete.in_use', { count: item.server_count }))
      return
    }
    setDeleteTarget(item)
  }

  const confirmDelete = async () => {
    const version = deleteTarget?.version
    if (!version) return
    setDeletingVersion(version)
    try {
      await javaApi.delete(version)
      toast.success(t('java.delete.success', { version }))
      setDeleteTarget(null)
      await loadInstalled()
    } catch (error) {
      toast.error(extractErrorMessage(error, t('server_settings.save_error'), t))
    } finally {
      setDeletingVersion(null)
    }
  }

  const checkRequiredJava = async () => {
    if (!mcVersion.trim()) return
    setRequiredLoading(true)
    try {
      const response = await javaApi.required(mcVersion.trim(), serverType || undefined)
      setRequiredMajor(response.data.required_major ?? response.data.java_version ?? null)
    } catch (error) {
      toast.error(extractErrorMessage(error, t('java.error.required_failed'), t))
      setRequiredMajor(null)
    } finally {
      setRequiredLoading(false)
    }
  }

  const downloadMajor = async (major: number) => {
    if (!Number.isInteger(major) || major < 8 || major > 99) {
      toast.error(t('java.error.invalid_version'))
      return
    }
    setDownloading(true)
    try {
      const response = await javaApi.download(major)
      if (!response.data.success) {
        throw new Error(t('java.error.download_failed'))
      }
      if (response.data.task_id) {
        setActiveTask({ id: response.data.task_id, progress: 5, status: 'running' })
      } else {
        setDownloading(false)
        await loadInstalled()
      }
      toast.success(t('java.download.started', { version: major }))
      window.dispatchEvent(new CustomEvent('task-started'))
    } catch (error) {
      setDownloading(false)
      toast.error(extractErrorMessage(error, t('java.error.download_failed'), t))
    }
  }

  const download = async () => {
    await downloadMajor(Number(downloadVersion))
  }

  const isRequiredInstalled =
    requiredMajor !== null && javas.some((j) => Boolean(j.installed) && j.major === requiredMajor)

  return {
    javas,
    loading,
    systemInfo,
    mcVersion,
    setMcVersion,
    serverType,
    setServerType,
    isCustomMcVersion,
    setIsCustomMcVersion,
    requiredMajor,
    isRequiredInstalled,
    requiredLoading,
    downloadVersion,
    setDownloadVersion,
    isCustomDownloadVersion,
    setIsCustomDownloadVersion,
    downloading,
    activeTask,
    deleteTarget,
    setDeleteTarget,
    deletingVersion,
    isTermux,
    loadInstalled,
    requestDelete,
    confirmDelete,
    checkRequiredJava,
    downloadMajor,
    download,
  }
}

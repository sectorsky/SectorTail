'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server mod lifecycle, toggling enabled/disabled states, and uploads.
 * JA: サーバーModの有効化/無効化切り替え、削除、およびアップロードを管理するカスタムフック。
 */
import { useState, useEffect, useCallback, useRef } from 'react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { getServerListSnapshot } from '@/lib/serverListStore'
import { extractErrorMessage, resolveLaunchMessage } from '@/lib/utils'
import { InstalledMod, ModInstallTask, UpdateInfo } from '@/types/mods'
import { useServerModTasks } from '@/hooks/useServerModTasks'
import { requestServerModJson, uploadServerModFiles } from '@/hooks/serverModsRequest'

export type { InstalledMod, UpdateInfo }

export interface PendingModConfirm {
  title: string
  description: string
  confirmLabel: string
  tone: 'danger' | 'warning' | 'info'
  onConfirm: () => Promise<void>
}

export function useServerMods(serverId: string, canRead: boolean, canWrite: boolean, canDelete: boolean) {
  const router = useRouter()
  const { t } = useI18n()

  const [server, setServer] = useState<any>(() => getServerListSnapshot().servers.find((item) => item.id === serverId) ?? null)
  const [mods, setMods] = useState<InstalledMod[]>([])
  const [updates, setUpdates] = useState<Record<string, UpdateInfo>>({})
  const [loading, setLoading] = useState(true)
  const [checkingUpdates, setCheckingUpdates] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploadFilename, setUploadFilename] = useState<string>('')
  const [uploadTargetDir, setUploadTargetDir] = useState<'auto' | 'mods' | 'plugins'>('auto')
  const [selectedMods, setSelectedMods] = useState<Set<string>>(new Set())
  const [needsRestart, setNeedsRestart] = useState(false)
  const [restarting, setRestarting] = useState(false)
  const [configCandidatesData, setConfigCandidatesData] = useState<{ filename: string; candidates: string[] } | null>(null)
  const [pendingConfirm, setPendingConfirm] = useState<PendingModConfirm | null>(null)
  const [confirmBusy, setConfirmBusy] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const refreshServer = useCallback(() => {
    if (!serverId) return
    serverApi.get(serverId).then((res) => {
      setServer(res.data)
      if (res.data?.status !== 'running') setNeedsRestart(false)
    }).catch(() => {})
  }, [serverId])

  useEffect(() => { refreshServer() }, [refreshServer])

  const notifyChange = useCallback(() => {
    if (server?.status === 'running') setNeedsRestart(true)
  }, [server?.status])

  const fetchMods = useCallback(async () => {
    if (!canRead || !serverId) return
    try {
      setLoading(true)
      const data = await requestServerModJson(serverId, '/mods', 'GET', undefined, t('common.error'), t)
      setMods(data.mods || [])
      setSelectedMods((prev) => {
        const next = new Set(prev)
        const currentNames = new Set((data.mods || []).map((m: InstalledMod) => m.filename))
        for (const name of next) if (!currentNames.has(name)) next.delete(name)
        return next
      })
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [serverId, canRead, t])

  const handleTaskSettled = useCallback(
    (settledTasks: ModInstallTask[]) => {
      if (settledTasks.some((task) => task.status === 'done')) {
        fetchMods()
        notifyChange()
      }
    },
    [fetchMods, notifyChange],
  )

  const { activeTasks, dismissTask } = useServerModTasks(serverId, { onTaskSettled: handleTaskSettled })
  useEffect(() => { fetchMods() }, [fetchMods])

  const checkUpdates = async () => {
    const filenames = mods.map((m) => m.filename)
    if (filenames.length === 0) return
    setCheckingUpdates(true)
    try {
      const data = await requestServerModJson(serverId, '/mods/check_updates', 'POST', { filenames }, t('common.error'), t)
      setUpdates(data.updates || {})
      toast.success(t('api.mods.updates_checked'))
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setCheckingUpdates(false)
    }
  }

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!canWrite) return
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return
    setUploading(true)
    const { count, failCount, lastError } = await uploadServerModFiles(
      serverId,
      files,
      uploadTargetDir,
      t,
      (label, pct) => {
        setUploadFilename(label)
        setUploadProgress(pct)
      },
    )
    setUploading(false)
    setUploadProgress(null)
    setUploadFilename('')
    if (count > 0) {
      toast.success(t('api.mods.upload_complete', { count }))
      fetchMods()
      notifyChange()
    }
    if (failCount > 0) {
      toast.error(failCount === 1 && lastError ? lastError : t('api.mods.bulk_upload_failed', { count: failCount }))
    }
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const toggleSelection = (filename: string) => {
    setSelectedMods((prev) => {
      const next = new Set(prev)
      if (next.has(filename)) next.delete(filename)
      else next.add(filename)
      return next
    })
  }

  const toggleAll = () => {
    setSelectedMods(selectedMods.size === mods.length ? new Set() : new Set(mods.map((m) => m.filename)))
  }

  const runBulkAction = async (action: 'enable' | 'disable' | 'delete', targetFiles: string[]) => {
    try {
      const data = await requestServerModJson(serverId, '/mods/bulk_action', 'POST', { action, filenames: targetFiles }, t('common.error'), t)
      toast.success(t('api.mods.bulk_update_result', { success: data.success?.length || 0, fail: data.failed?.length || 0 }))
      fetchMods()
      if (data.success?.length > 0) notifyChange()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const bulkAction = async (action: 'enable' | 'disable' | 'delete', specificFiles?: string[]) => {
    const targetFiles = specificFiles || Array.from(selectedMods)
    if (targetFiles.length === 0) return
    if (action === 'delete') {
      if (!canDelete) return
      setPendingConfirm({
        title: t('common.delete'),
        description: t('common.confirm_delete'),
        confirmLabel: t('common.delete'),
        tone: 'danger',
        onConfirm: () => runBulkAction('delete', targetFiles),
      })
      return
    }
    if (!canWrite) return
    await runBulkAction(action, targetFiles)
  }

  const installUpdatesList = async (filenames: string[]) => {
    let success = 0
    let fail = 0
    for (const fname of filenames) {
      const upd = updates[fname]
      try {
        await requestServerModJson(serverId, '/mods/update_install', 'POST', { old_filename: fname, file_url: upd.file_url, new_filename: upd.new_filename }, t('common.error'), t)
        success++
      } catch { fail++ }
    }
    if (filenames.length === 1 && success === 1) toast.success(t('api.mods.update_successful'))
    else toast.success(t('api.mods.bulk_update_result', { success, fail }))
    fetchMods()
    checkUpdates()
    if (success > 0) notifyChange()
  }

  const bulkUpdate = () => {
    const toUpdate = Array.from(selectedMods).filter((f) => updates[f]?.status === 'update_available')
    if (toUpdate.length === 0) return toast.error(t('api.mods.no_updatable_selected'))
    setPendingConfirm({
      title: t('api.mods.update_btn'),
      description: t('api.mods.bulk_update_confirm', { count: toUpdate.length }),
      confirmLabel: t('api.mods.update_btn'),
      tone: 'warning',
      onConfirm: () => installUpdatesList(toUpdate),
    })
  }

  const performSingleUpdate = (filename: string) => {
    const upd = updates[filename]
    if (!upd || upd.status !== 'update_available' || !upd.file_url) return
    setPendingConfirm({
      title: t('api.mods.update_btn'),
      description: t('api.mods.bulk_update_confirm', { count: 1 }),
      confirmLabel: t('api.mods.update_btn'),
      tone: 'warning',
      onConfirm: () => installUpdatesList([filename]),
    })
  }

  const rollbackMod = (filename: string) => {
    setPendingConfirm({
      title: t('api.mods.rollback_btn'),
      description: t('api.mods.rollback_confirm', { filename }),
      confirmLabel: t('api.mods.rollback_btn'),
      tone: 'warning',
      onConfirm: async () => {
        try {
          const restored = filename.replace(/\.old$/, '')
          const prefix = restored.replace(/[-_][0-9vV].*$/, '').toLowerCase()
          const curr = mods.find((m) => m.filename.endsWith('.jar') && !m.filename.endsWith('.old') && m.filename.toLowerCase().startsWith(prefix))
          await requestServerModJson(serverId, '/mods/rollback', 'POST', { old_filename: filename, current_filename: curr ? curr.filename : restored }, t('common.error'), t)
          toast.success(t('api.mods.rollback_successful'))
          fetchMods()
          notifyChange()
        } catch (e: unknown) {
          toast.error(extractErrorMessage(e, t('common.error'), t))
        }
      },
    })
  }

  const closeConfirm = () => { if (!confirmBusy) setPendingConfirm(null) }
  const executePendingConfirm = async () => {
    if (!pendingConfirm || confirmBusy) return
    setConfirmBusy(true)
    try {
      await pendingConfirm.onConfirm()
      setPendingConfirm(null)
    } finally {
      setConfirmBusy(false)
    }
  }

  const openConfig = async (filename: string) => {
    try {
      const data = await requestServerModJson(serverId, `/mods/config_candidates?filename=${encodeURIComponent(filename)}`, 'GET', undefined, t('common.error'), t)
      const candidates: string[] = data.candidates || []
      if (candidates.length === 0) toast.error(t('api.mods.no_configs'))
      else if (candidates.length === 1) router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(candidates[0])}`)
      else setConfigCandidatesData({ filename, candidates })
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const handleRestartServer = async () => {
    setRestarting(true)
    try {
      toast.success(resolveLaunchMessage(await serverApi.restart(serverId), t('server_detail.restart_success'), t))
      setNeedsRestart(false)
      refreshServer()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setRestarting(false)
    }
  }

  return {
    server, mods, updates, loading, checkingUpdates, uploading, uploadProgress, uploadFilename, uploadTargetDir, setUploadTargetDir,
    selectedMods, activeTasks, dismissTask, fileInputRef, needsRestart, restarting, configCandidatesData, setConfigCandidatesData,
    pendingConfirm, confirmBusy, closeConfirm, executePendingConfirm,
    fetchMods, checkUpdates, handleFileUpload, toggleSelection, toggleAll, bulkAction, bulkUpdate, performSingleUpdate, rollbackMod, openConfig, handleRestartServer, notifyChange,
  }
}

'use client';

/**
 * EN: Custom hook managing server mod lifecycle, toggling enabled/disabled states, and uploads.
 * JA: サーバーModの有効化/無効化切り替え、削除、およびアップロードを管理するカスタムフック。
 */

import { useState, useEffect, useCallback, useRef } from 'react'
import { useRouter } from 'next/navigation'
import toast from 'react-hot-toast'
import Cookies from 'js-cookie'
import axios from 'axios'
import { getApiBase, serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage, extractFetchError } from '@/lib/utils'
import { InstalledMod, ModInstallTask, UpdateInfo } from '@/types/mods'
import { useServerModTasks } from '@/hooks/useServerModTasks'

export type { InstalledMod, UpdateInfo }

function buildModAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const token = Cookies.get('token')
  return {
    ...(extra || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  }
}

export function useServerMods(serverId: string, canRead: boolean, canWrite: boolean, canDelete: boolean) {
  const router = useRouter()
  const { t } = useI18n()

  const [server, setServer] = useState<any>(null)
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

  const postModJson = useCallback(async (path: string, body: unknown) => {
    const res = await fetch(`${getApiBase()}/api/servers/${encodeURIComponent(serverId)}${path}`, {
      method: 'POST',
      headers: buildModAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(body),
    })
    if (!res.ok) throw await extractFetchError(res, t('common.error'), t)
    return res.json()
  }, [serverId, t])

  const fetchMods = useCallback(async () => {
    if (!canRead || !serverId) return
    try {
      setLoading(true)
      const res = await fetch(`${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods`, {
        headers: buildModAuthHeaders(),
      })
      if (!res.ok) throw await extractFetchError(res, t('common.error'), t)
      const data = await res.json()
      setMods(data.mods || [])
      setSelectedMods((prev) => {
        const next = new Set(prev)
        const currentNames = new Set((data.mods || []).map((m: any) => m.filename))
        for (const name of next) if (!currentNames.has(name)) next.delete(name)
        return next
      })
    } catch (e: any) {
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
    [fetchMods, notifyChange]
  )

  const { activeTasks, dismissTask } = useServerModTasks(serverId, {
    onTaskSettled: handleTaskSettled,
  })

  useEffect(() => { fetchMods() }, [fetchMods])

  const checkUpdates = async () => {
    const filenames = mods.map((m) => m.filename)
    if (filenames.length === 0) return
    setCheckingUpdates(true)
    try {
      const data = await postModJson('/mods/check_updates', { filenames })
      setUpdates(data.updates || {})
      toast.success(t('api.mods.updates_checked'))
    } catch (e: any) {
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
    let count = 0, failCount = 0, lastError = ''
    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      try {
        const formData = new FormData()
        formData.append('file', file)
        setUploadProgress(0)
        setUploadFilename(files.length > 1 ? `[${i + 1}/${files.length}] ${file.name}` : file.name)
        const targetQuery =
          uploadTargetDir !== 'auto' ? `?target_dir=${encodeURIComponent(uploadTargetDir)}` : ''
        await axios.post(
          `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/upload${targetQuery}`,
          formData,
          {
            headers: buildModAuthHeaders(),
            onUploadProgress: (p) => p.total && setUploadProgress(Math.round((p.loaded * 100) / p.total)),
          }
        )
        count++
      } catch (err: any) {
        failCount++
        lastError = extractErrorMessage(err, t('common.error'), t)
      }
    }
    setUploading(false)
    setUploadProgress(null)
    setUploadFilename('')
    if (fileInputRef.current) fileInputRef.current.value = ''
    if (count > 0) {
      toast.success(t('api.mods.upload_success', { count }))
      notifyChange()
    }
    if (failCount > 0) {
      toast.error(lastError || t('common.error'))
    }
    fetchMods()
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

  const bulkAction = async (action: 'enable' | 'disable' | 'delete', specificFiles?: string[]) => {
    const targetFiles = specificFiles || Array.from(selectedMods)
    if (targetFiles.length === 0) return
    if (action === 'delete' && (!canDelete || !confirm(t('common.confirm_delete')))) return
    if ((action === 'enable' || action === 'disable') && !canWrite) return

    try {
      const data = await postModJson('/mods/bulk_action', { action, filenames: targetFiles })
      toast.success(t('api.mods.bulk_update_result', { success: data.success?.length || 0, fail: data.failed?.length || 0 }))
      fetchMods()
      if (data.success?.length > 0) notifyChange()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const bulkUpdate = async () => {
    const toUpdate = Array.from(selectedMods).filter((f) => updates[f]?.status === 'update_available')
    if (toUpdate.length === 0) return toast.error(t('api.mods.no_updatable_selected'))
    if (!confirm(t('api.mods.bulk_update_confirm', { count: toUpdate.length }))) return

    let success = 0, fail = 0
    for (const fname of toUpdate) {
      const upd = updates[fname]
      try {
        await postModJson('/mods/update_install', {
          old_filename: fname,
          file_url: upd.file_url,
          new_filename: upd.new_filename,
        })
        success++
      } catch { fail++ }
    }
    toast.success(t('api.mods.bulk_update_result', { success, fail }))
    fetchMods()
    checkUpdates()
    if (success > 0) notifyChange()
  }

  const performSingleUpdate = async (filename: string) => {
    const upd = updates[filename]
    if (!upd || upd.status !== 'update_available' || !upd.file_url) return
    if (!confirm(t('api.mods.bulk_update_confirm', { count: 1 }))) return

    try {
      await postModJson('/mods/update_install', {
        old_filename: filename,
        file_url: upd.file_url,
        new_filename: upd.new_filename,
      })
      toast.success(t('api.mods.update_successful'))
      fetchMods()
      checkUpdates()
      notifyChange()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const rollbackMod = async (filename: string) => {
    if (!confirm(t('api.mods.rollback_confirm', { filename }))) return
    try {
      const restored = filename.replace(/\.old$/, '')
      const prefix = restored.replace(/[-_][0-9vV].*$/, '').toLowerCase()
      const curr = mods.find((m) => m.filename.endsWith('.jar') && !m.filename.endsWith('.old') && m.filename.toLowerCase().startsWith(prefix))
      await postModJson('/mods/rollback', {
        old_filename: filename,
        current_filename: curr ? curr.filename : restored,
      })
      toast.success(t('api.mods.rollback_successful'))
      fetchMods()
      notifyChange()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const openConfig = async (filename: string) => {
    try {
      const res = await fetch(
        `${getApiBase()}/api/servers/${encodeURIComponent(serverId)}/mods/config_candidates?filename=${encodeURIComponent(filename)}`,
        {
          headers: buildModAuthHeaders(),
        }
      )
      if (!res.ok) throw await extractFetchError(res, t('common.error'), t)
      const data = await res.json()
      const candidates: string[] = data.candidates || []
      if (candidates.length === 0) toast.error(t('api.mods.no_configs'))
      else if (candidates.length === 1) router.push(`/servers/${serverId}/files?path=${encodeURIComponent(candidates[0])}`)
      else setConfigCandidatesData({ filename, candidates })
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const handleRestartServer = async () => {
    setRestarting(true)
    try {
      await serverApi.restart(serverId)
      toast.success(t('server_detail.restart_success'))
      setNeedsRestart(false)
      refreshServer()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setRestarting(false)
    }
  }

  return {
    server, mods, updates, loading, checkingUpdates, uploading, uploadProgress, uploadFilename, uploadTargetDir, setUploadTargetDir,
    selectedMods, activeTasks, dismissTask, fileInputRef, needsRestart, restarting, configCandidatesData, setConfigCandidatesData,
    fetchMods, checkUpdates, handleFileUpload, toggleSelection, toggleAll, bulkAction, bulkUpdate, performSingleUpdate, rollbackMod, openConfig, handleRestartServer, notifyChange,
  }
}

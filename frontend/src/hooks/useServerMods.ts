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
import { InstalledMod, UpdateInfo } from '@/types/mods'
import { useServerModTasks } from '@/hooks/useServerModTasks'

export type { InstalledMod, UpdateInfo }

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
  const [selectedMods, setSelectedMods] = useState<Set<string>>(new Set())
  const [needsRestart, setNeedsRestart] = useState(false)
  const [restarting, setRestarting] = useState(false)
  const [configCandidatesData, setConfigCandidatesData] = useState<{ filename: string; candidates: string[] } | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)
  const activeTasks = useServerModTasks(serverId)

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
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` },
      })
      if (!res.ok) throw new Error()
      const data = await res.json()
      setMods(data.mods || [])
      setSelectedMods((prev) => {
        const next = new Set(prev)
        const currentNames = new Set((data.mods || []).map((m: any) => m.filename))
        for (const name of next) if (!currentNames.has(name)) next.delete(name)
        return next
      })
    } catch {
      toast.error(t('common.error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, canRead, t])

  const prevTasksCount = useRef(0)
  useEffect(() => {
    if (prevTasksCount.current > 0 && activeTasks.length === 0) {
      fetchMods()
      notifyChange()
    }
    prevTasksCount.current = activeTasks.length
  }, [activeTasks.length, fetchMods, notifyChange])

  useEffect(() => { fetchMods() }, [fetchMods])

  const checkUpdates = async () => {
    const filenames = mods.map((m) => m.filename)
    if (filenames.length === 0) return
    setCheckingUpdates(true)
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/check_updates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ filenames }),
      })
      if (!res.ok) throw new Error()
      const data = await res.json()
      setUpdates(data.updates || {})
      toast.success(t('api.mods.updates_checked'))
    } catch (e: any) {
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
    } finally {
      setCheckingUpdates(false)
    }
  }

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!canWrite) return
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return

    setUploading(true)
    let count = 0
    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      try {
        const formData = new FormData()
        formData.append('file', file)
        setUploadProgress(0)
        setUploadFilename(files.length > 1 ? `[${i + 1}/${files.length}] ${file.name}` : file.name)
        await axios.post(`${getApiBase()}/api/servers/${serverId}/mods/upload`, formData, {
          headers: { Authorization: `Bearer ${Cookies.get('token')}` },
          onUploadProgress: (p) => p.total && setUploadProgress(Math.round((p.loaded * 100) / p.total)),
        })
        count++
      } catch {}
    }
    setUploading(false)
    setUploadProgress(null)
    setUploadFilename('')
    if (fileInputRef.current) fileInputRef.current.value = ''
    toast.success(t('api.mods.upload_success', { count }))
    fetchMods()
    if (count > 0) notifyChange()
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
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/bulk_action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ action, filenames: targetFiles }),
      })
      if (!res.ok) throw new Error()
      const data = await res.json()
      toast.success(t('api.mods.bulk_update_result', { success: data.success?.length || 0, fail: data.failed?.length || 0 }))
      fetchMods()
      if (data.success?.length > 0) notifyChange()
    } catch (e: any) {
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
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
        const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/update_install`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
          body: JSON.stringify({ old_filename: fname, file_url: upd.file_url, new_filename: upd.new_filename }),
        })
        if (!res.ok) throw new Error()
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
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/update_install`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ old_filename: filename, file_url: upd.file_url, new_filename: upd.new_filename }),
      })
      if (!res.ok) throw new Error()
      toast.success(t('api.mods.update_successful'))
      fetchMods()
      checkUpdates()
      notifyChange()
    } catch (e: any) {
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
    }
  }

  const rollbackMod = async (filename: string) => {
    if (!confirm(t('api.mods.rollback_confirm', { filename }))) return
    try {
      const restored = filename.replace(/\.old$/, '')
      const prefix = restored.replace(/[-_][0-9vV].*$/, '').toLowerCase()
      const curr = mods.find((m) => m.filename.endsWith('.jar') && !m.filename.endsWith('.old') && m.filename.toLowerCase().startsWith(prefix))
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/rollback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${Cookies.get('token')}` },
        body: JSON.stringify({ old_filename: filename, current_filename: curr ? curr.filename : restored }),
      })
      if (!res.ok) throw new Error()
      toast.success(t('api.mods.rollback_successful'))
      fetchMods()
      notifyChange()
    } catch (e: any) {
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
    }
  }

  const openConfig = async (filename: string) => {
    try {
      const res = await fetch(`${getApiBase()}/api/servers/${serverId}/mods/config_candidates?filename=${encodeURIComponent(filename)}`, {
        headers: { Authorization: `Bearer ${Cookies.get('token')}` },
      })
      if (!res.ok) throw new Error()
      const data = await res.json()
      const candidates: string[] = data.candidates || []
      if (candidates.length === 0) toast.error(t('api.mods.no_configs'))
      else if (candidates.length === 1) router.push(`/servers/${serverId}/files?path=${encodeURIComponent(candidates[0])}`)
      else setConfigCandidatesData({ filename, candidates })
    } catch (e: any) {
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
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
      toast.error(e.message?.startsWith('i18n:') ? t(e.message.slice(5)) : t('common.error'))
    } finally {
      setRestarting(false)
    }
  }

  return {
    server,
    mods,
    updates,
    loading,
    checkingUpdates,
    uploading,
    uploadProgress,
    uploadFilename,
    selectedMods,
    activeTasks,
    fileInputRef,
    needsRestart,
    restarting,
    configCandidatesData,
    setConfigCandidatesData,
    fetchMods,
    checkUpdates,
    handleFileUpload,
    toggleSelection,
    toggleAll,
    bulkAction,
    bulkUpdate,
    performSingleUpdate,
    rollbackMod,
    openConfig,
    handleRestartServer,
    notifyChange,
  }
}

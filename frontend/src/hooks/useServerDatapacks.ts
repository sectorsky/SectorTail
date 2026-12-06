'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: React hook managing world datapack listing, uploads, toggles, deletion, and live console apply state.
 * JA: ワールドデータパックの一覧取得・アップロード・切替・削除・稼働中ライブ適用の状態管理フック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { datapacksApi, type DatapackItem, type DatapackListResponse } from '@/lib/api/datapacks'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'

export interface LiveApplyPrompt {
  action: 'reload' | 'enable' | 'disable'
  name?: string
}

export function useServerDatapacks(serverId: string, enabled: boolean, canConsoleWrite: boolean) {
  const { t } = useI18n()
  const [data, setData] = useState<DatapackListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [busyName, setBusyName] = useState<string | null>(null)
  const [applyingLive, setApplyingLive] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<DatapackItem | null>(null)
  const [livePrompt, setLivePrompt] = useState<LiveApplyPrompt | null>(null)
  const uploadInputRef = useRef<HTMLInputElement | null>(null)

  const refresh = useCallback(async () => {
    if (!enabled) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const res = await datapacksApi.list(serverId)
      setData(res.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [enabled, serverId, t])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const promptLiveIfRunning = useCallback(
    (running: boolean, action: 'reload' | 'enable' | 'disable', name?: string) => {
      if (running && canConsoleWrite) {
        setLivePrompt({ action, name })
      }
    },
    [canConsoleWrite],
  )

  const handleUploadChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    e.target.value = ''
    setUploading(true)
    try {
      const res = await datapacksApi.upload(serverId, file)
      toast.success(translateI18nText(res.data.message, t, t('datapacks.upload_success')))
      await refresh()
      promptLiveIfRunning(res.data.server_running, 'reload')
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setUploading(false)
    }
  }

  const handleToggle = async (item: DatapackItem) => {
    setBusyName(item.name)
    try {
      const nextEnable = !item.enabled
      const res = await datapacksApi.toggle(serverId, item.name, nextEnable)
      toast.success(translateI18nText(res.data.message, t, t('datapacks.toggle_success')))
      await refresh()
      promptLiveIfRunning(res.data.server_running, nextEnable ? 'enable' : 'disable', res.data.base_name)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusyName(null)
    }
  }

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return
    const target = pendingDelete
    setBusyName(target.name)
    try {
      const res = await datapacksApi.remove(serverId, target.name)
      toast.success(translateI18nText(res.data.message, t, t('datapacks.delete_success')))
      setPendingDelete(null)
      await refresh()
      promptLiveIfRunning(res.data.server_running, 'reload')
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusyName(null)
    }
  }

  const handleApplyLive = async (prompt: LiveApplyPrompt) => {
    setApplyingLive(true)
    try {
      const res = await datapacksApi.applyLive(serverId, prompt)
      toast.success(translateI18nText(res.data.message, t, t('datapacks.live_apply_success')))
      setLivePrompt(null)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setApplyingLive(false)
    }
  }

  const handleInstalled = async (serverRunning: boolean) => {
    await refresh()
    promptLiveIfRunning(serverRunning, 'reload')
  }

  return {
    data,
    loading,
    uploading,
    busyName,
    applyingLive,
    pendingDelete,
    setPendingDelete,
    livePrompt,
    setLivePrompt,
    uploadInputRef,
    refresh,
    handleUploadChange,
    handleToggle,
    handleConfirmDelete,
    handleApplyLive,
    handleInstalled,
  }
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing world metadata, ZIP export, reset backups list/restore, and ZIP import confirmation state.
 * JA: ワールド情報取得、ZIP エクスポート、リセット退避アーカイブ一覧/復元、およびインポート確認状態を管理するフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export interface DimensionInfo {
  id: string
  name: string
  path: string
  exists: boolean
  resettable: boolean
  size_mb: number
}

export interface WorldInfo {
  has_worlds?: boolean
  level_name: string
  seed?: string | null
  level_seed: string | null
  total_size_mb: number
  server_type: string
  is_proxy: boolean
  dimensions: DimensionInfo[]
}

export interface WorldResetBackup {
  filename: string
  dimension: string
  size_bytes: number
  size_mb: number
  created_at: string
}

export function useWorldManagement(serverId: string | number, isProxy: boolean, canWrite: boolean) {
  const { t } = useI18n()
  const [worldInfo, setWorldInfo] = useState<WorldInfo | null>(null)
  const [resetBackups, setResetBackups] = useState<WorldResetBackup[]>([])
  const [loading, setLoading] = useState(true)
  const [copiedSeed, setCopiedSeed] = useState(false)
  const [targetDim, setTargetDim] = useState<DimensionInfo | null>(null)
  const [resetting, setResetting] = useState(false)
  const [importing, setImporting] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [restoreTarget, setRestoreTarget] = useState<WorldResetBackup | null>(null)
  const [restoring, setRestoring] = useState(false)
  const [pendingImportFile, setPendingImportFile] = useState<File | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const loadWorldInfo = useCallback(async () => {
    if (isProxy) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const [infoRes, backupsRes] = await Promise.all([
        serverApi.getWorldInfo(serverId),
        serverApi.listWorldResetBackups(serverId).catch(() => ({ data: [] })),
      ])
      setWorldInfo(infoRes.data)
      setResetBackups(Array.isArray(backupsRes.data) ? (backupsRes.data as WorldResetBackup[]) : [])
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [serverId, isProxy, t])

  useEffect(() => {
    void loadWorldInfo()
  }, [loadWorldInfo])

  const copySeed = () => {
    if (!worldInfo?.level_seed) return
    navigator.clipboard.writeText(worldInfo.level_seed)
    setCopiedSeed(true)
    setTimeout(() => setCopiedSeed(false), 2000)
  }

  const handleExecuteReset = async () => {
    if (!targetDim || !canWrite) return
    setResetting(true)
    try {
      await serverApi.resetDimension(serverId, targetDim.id)
      toast.success(t('world_manager.reset_success', { dimension: targetDim.name }))
      setTargetDim(null)
      void loadWorldInfo()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.reset_failed'), t))
    } finally {
      setResetting(false)
    }
  }

  const handleExportWorld = async () => {
    if (exporting) return
    setExporting(true)
    try {
      const res = await serverApi.exportWorld(serverId)
      const disp = String(res.headers?.['content-disposition'] || '')
      const m = disp.match(/filename="?([^"]+)"?/i)
      const dlName = m?.[1] || `${worldInfo?.level_name || 'world'}.zip`
      const blobUrl = URL.createObjectURL(res.data as Blob)
      const a = document.createElement('a')
      a.href = blobUrl
      a.download = dlName
      a.click()
      URL.revokeObjectURL(blobUrl)
      toast.success(t('world_manager.export_success'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.export_failed'), t))
    } finally {
      setExporting(false)
    }
  }

  const handleConfirmRestore = async () => {
    if (!restoreTarget || !canWrite) return
    setRestoring(true)
    try {
      await serverApi.restoreWorldResetBackup(serverId, restoreTarget.filename)
      toast.success(t('world_manager.restore_backup_success', { filename: restoreTarget.filename }))
      setRestoreTarget(null)
      void loadWorldInfo()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.restore_backup_failed'), t))
    } finally {
      setRestoring(false)
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file || !canWrite) return
    setPendingImportFile(file)
  }

  const handleCancelImport = () => {
    if (importing) return
    setPendingImportFile(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  const handleConfirmImport = async () => {
    if (!pendingImportFile || !canWrite) return
    setImporting(true)
    try {
      await serverApi.importWorld(serverId, pendingImportFile)
      toast.success(t('world_manager.import_success'))
      setPendingImportFile(null)
      void loadWorldInfo()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('world_manager.import_failed'), t))
    } finally {
      setImporting(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  return {
    worldInfo,
    resetBackups,
    loading,
    copiedSeed,
    targetDim,
    setTargetDim,
    resetting,
    importing,
    exporting,
    restoreTarget,
    setRestoreTarget,
    restoring,
    pendingImportFile,
    fileInputRef,
    copySeed,
    handleExecuteReset,
    handleExportWorld,
    handleConfirmRestore,
    handleFileChange,
    handleCancelImport,
    handleConfirmImport,
  }
}

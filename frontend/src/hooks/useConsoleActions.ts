'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook for saving and clearing the console output.
 * JA: コンソール出力の保存と消去を提供するカスタムフック。
 */

import { useState } from 'react'
import toast from 'react-hot-toast'

import { stripAnsi } from '@/lib/ansiParser'
import { consoleApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface UseConsoleActionsParams {
  serverId: string
  t: (key: string, params?: Record<string, string | number>) => string
  logs: string[]
  setLogs: React.Dispatch<React.SetStateAction<string[]>>
}

export function useConsoleActions({ serverId, t, logs, setLogs }: UseConsoleActionsParams) {
  const [confirmClearShared, setConfirmClearShared] = useState(false)
  const [clearingShared, setClearingShared] = useState(false)

  const downloadLogs = () => {
    const cleanText = logs.map((l) => stripAnsi(l)).join('\n')
    const blob = new Blob([cleanText], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `console_${serverId}_${new Date().toISOString().slice(0, 10)}.log`
    a.click()
    URL.revokeObjectURL(url)
  }

  const clearLocalView = () => setLogs([])

  const confirmClearSharedLogs = async () => {
    setClearingShared(true)
    try {
      await consoleApi.clearLogs(serverId)
      setLogs([])
      setConfirmClearShared(false)
      toast.success(t('console.cleared_shared'))
    } catch (err: any) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setClearingShared(false)
    }
  }

  return {
    confirmClearShared,
    setConfirmClearShared,
    clearingShared,
    downloadLogs,
    clearLocalView,
    confirmClearSharedLogs,
  }
}

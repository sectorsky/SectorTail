// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook encapsulating Monaco noise filtering, file opening, encoding reload/conversion, and first-save backup prompts.
 * JA: Monaco 由来のキャンセル雑音抑制、ファイル開閉、文字コード再読込・変換、および初回保存バックアップ確認を統合するフック。
 */

import { useState, useEffect, useRef, useCallback } from 'react'
import { fileApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { extractErrorMessage } from '@/lib/utils'
import { isMonacoCancelation } from '@/hooks/useMonacoTheme'
import type { EditorTab } from '@/hooks/useEditorState'
import toast from 'react-hot-toast'

const CRITICAL_CONFIG_EXT_RE = /\.(properties|ya?ml|toml|json|conf|ini)$/i

const NOISE_PATTERNS = [
  /\bcancelation\b/i,
  /\bcanceled\b/i,
  /\bcancelled\b/i,
  /\baborted\b/i,
  /\boperation is manually canceled\b/i,
  /\bcoerceError\b/,
  /\bResolvedPath\b/,
  /\bdispose\b/i,
  /\bModel is disposed\b/i,
]

const NOISE_NAMES = new Set([
  'Canceled',
  'CancellationError',
  'AbortError',
  'CodeExpectedError',
])

function safeStringify(reason: unknown): string {
  if (reason == null) return ''
  if (typeof reason === 'string') return reason
  if (reason instanceof Error) return `${reason.name}: ${reason.message}`
  try {
    const r = reason as Record<string, unknown>
    const name = typeof r.name === 'string' ? r.name : ''
    const message = typeof r.message === 'string' ? r.message : ''
    if (name || message) return `${name}${name && message ? ': ' : ''}${message}`
    const json = JSON.stringify(reason)
    if (json && json !== '{}') return json
  } catch {
    // EN: Ignore unserializable rejection values safely.
    // JA: JSON 化できない拒否値を安全に無視する。
  }
  return Object.prototype.toString.call(reason)
}

function isMonacoNoise(reason: unknown, message: string): boolean {
  if (isMonacoCancelation(reason)) return true
  if (reason == null) return true
  if (typeof reason === 'object' && reason !== null) {
    const r = reason as Record<string, unknown>
    if (typeof r.name === 'string' && NOISE_NAMES.has(r.name)) return true
    if (r.type === 'cancelation' || r.type === 'cancellation') return true
    if (r.msg === 'operation is manually canceled') return true
    if (Object.keys(r).length === 0) return true
  }
  if (!message || message === '[object Object]') return true
  return NOISE_PATTERNS.some((pat) => pat.test(message))
}

interface UseEditorActionsArgs {
  serverId: string
  canWrite?: boolean
  tabs: EditorTab[]
  activeTab: EditorTab | null
  openFile: (path: string, name: string, content: string, isReadOnly?: boolean) => void
  reloadFile: (path: string, content: string, encoding: string) => void
  closeFile: (path: string) => void
  markSaved: (path: string, encoding?: string) => void
  onMobileOpen?: () => void
  onExitNavigate: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export function useEditorActions({
  serverId,
  canWrite = true,
  tabs,
  activeTab,
  openFile,
  reloadFile,
  closeFile,
  markSaved,
  onMobileOpen,
  onExitNavigate,
  t,
}: UseEditorActionsArgs) {
  const [isSaving, setIsSaving] = useState(false)
  const [showBackupModal, setShowBackupModal] = useState(false)
  const [pendingSavePath, setPendingSavePath] = useState<string | null>(null)
  const [encodingTarget, setEncodingTarget] = useState<string | null>(null)
  const [confirmTarget, setConfirmTarget] = useState<string | 'exit' | null>(null)
  const promptedBackupPathsRef = useRef<Set<string>>(new Set())

  // EN: Suppress non-actionable cancellation rejections from Monaco editor lifecycle.
  // JA: Monaco エディタのライフサイクルに起因する無害なキャンセル例外を抑制。
  useEffect(() => {
    const handleUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason
      const message = safeStringify(reason)
      if (isMonacoNoise(reason, message)) {
        event.preventDefault()
        event.stopImmediatePropagation()
        logger.debug('[editor] swallowed monaco rejection', { message })
        return
      }
      logger.warn('[editor] unhandled rejection', { message, reason: safeStringify(reason) })
      try {
        toast.error(t('editor.runtime_error_hint'), { id: 'editor-runtime-noise' })
      } catch {
        // EN: Skip notification when toast provider is unmounted.
        // JA: Toast 未マウント時のエラー通知をスキップする。
      }
    }

    const handleError = (event: ErrorEvent) => {
      const message = event.message || ''
      if (message === '[object Object]' || /coerceError|ResolvedPath|monaco/i.test(message)) {
        event.preventDefault()
        event.stopImmediatePropagation()
      }
    }

    window.addEventListener('unhandledrejection', handleUnhandledRejection, true)
    window.addEventListener('error', handleError, true)
    return () => {
      window.removeEventListener('unhandledrejection', handleUnhandledRejection, true)
      window.removeEventListener('error', handleError, true)
    }
  }, [t])

  const handleOpenFile = useCallback(async (path: string, name: string) => {
    const tid = toast.loading(t('editor.loading'))
    try {
      const res = await fileApi.read(serverId, path)
      openFile(path, name, res.data.content, !canWrite)
      toast.dismiss(tid)
      onMobileOpen?.()
    } catch (err) {
      logger.warn('[editor] open file failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(extractErrorMessage(err, t('editor.file_not_found'), t), { id: tid })
    }
  }, [serverId, canWrite, openFile, onMobileOpen, t])

  const performSave = useCallback(async (path: string, content: string, encoding?: string) => {
    if (!canWrite) return
    setIsSaving(true)
    try {
      await fileApi.write(serverId, path, content, encoding)
      markSaved(path, encoding)
      toast.success(t('editor.saved'))
    } catch (err) {
      logger.warn('[editor] write failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(extractErrorMessage(err, t('editor.save_error'), t))
    } finally {
      setIsSaving(false)
    }
  }, [canWrite, serverId, markSaved, t])

  const handleSaveRequest = useCallback((path: string) => {
    if (!canWrite) return
    const tab = tabs.find(item => item.path === path)
    if (!tab || tab.isReadOnly) return
    if (CRITICAL_CONFIG_EXT_RE.test(path) && !promptedBackupPathsRef.current.has(path)) {
      setPendingSavePath(path)
      setShowBackupModal(true)
      return
    }
    performSave(path, tab.content, tab.encoding).catch((err) => {
      logger.warn('[editor] save failed', { error: err instanceof Error ? err.message : String(err) })
    })
  }, [canWrite, tabs, performSave])

  const handleConfirmBackupAndSave = useCallback(async () => {
    if (!pendingSavePath) return
    const targetPath = pendingSavePath
    const tab = tabs.find(item => item.path === targetPath)
    setShowBackupModal(false)
    setPendingSavePath(null)
    try {
      await fileApi.copy(serverId, targetPath, `${targetPath}.bak`)
      promptedBackupPathsRef.current.add(targetPath)
      await performSave(targetPath, tab?.content || '', tab?.encoding)
    } catch (err) {
      logger.warn('[editor] backup copy failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(extractErrorMessage(err, t('editor.save_error'), t))
    }
  }, [pendingSavePath, tabs, serverId, performSave, t])

  const handleSkipBackupAndSave = useCallback(() => {
    if (!pendingSavePath) return
    const targetPath = pendingSavePath
    const tab = tabs.find(item => item.path === targetPath)
    promptedBackupPathsRef.current.add(targetPath)
    setShowBackupModal(false)
    setPendingSavePath(null)
    performSave(targetPath, tab?.content || '', tab?.encoding).catch((err) => {
      logger.warn('[editor] backup-skip save failed', { error: err instanceof Error ? err.message : String(err) })
    })
  }, [pendingSavePath, tabs, performSave])

  // EN: Re-read clean files in the newly picked charset, or prompt encode-on-save if dirty.
  // JA: 未変更時は指定文字コードでファイル内容を再読込し、編集済み時は変換保存ダイアログを開く。
  const handleEncodingChange = useCallback(async (nextEncoding: string) => {
    if (!activeTab) return
    const currentEnc = activeTab.encoding || 'utf-8'
    if (nextEncoding === currentEnc) return
    if (activeTab.isDirty) {
      setEncodingTarget(nextEncoding)
      return
    }
    try {
      const res = await fileApi.read(serverId, activeTab.path, nextEncoding)
      reloadFile(activeTab.path, res.data.content, nextEncoding)
    } catch (err) {
      logger.warn('[editor] encoding reload failed', { error: err instanceof Error ? err.message : String(err) })
      toast.error(extractErrorMessage(err, t('editor.file_not_found'), t))
    }
  }, [activeTab, serverId, reloadFile, t])

  const handleEncodingConvert = useCallback(() => {
    if (!encodingTarget || !activeTab) {
      setEncodingTarget(null)
      return
    }
    const target = encodingTarget
    setEncodingTarget(null)
    performSave(activeTab.path, activeTab.content, target).catch((err) => {
      logger.warn('[editor] encoding-convert save failed', { error: err instanceof Error ? err.message : String(err) })
    })
  }, [encodingTarget, activeTab, performSave])

  const handleCloseRequest = useCallback((path: string) => {
    const tab = tabs.find(item => item.path === path)
    if (tab?.isDirty) setConfirmTarget(path)
    else closeFile(path)
  }, [tabs, closeFile])

  const handleExitRequest = useCallback(() => {
    if (tabs.some(tab => tab.isDirty)) setConfirmTarget('exit')
    else onExitNavigate()
  }, [tabs, onExitNavigate])

  const handleConfirmSaveAndClose = useCallback(async () => {
    if (confirmTarget && confirmTarget !== 'exit') {
      const tab = tabs.find(item => item.path === confirmTarget)
      if (tab) {
        try {
          await performSave(tab.path, tab.content, tab.encoding)
        } catch (err) {
          logger.warn('[editor] save-and-close failed', { error: err instanceof Error ? err.message : String(err) })
        }
        closeFile(tab.path)
      }
    }
    setConfirmTarget(null)
  }, [confirmTarget, tabs, performSave, closeFile])

  const handleConfirmCloseWithoutSaving = useCallback(() => {
    if (confirmTarget === 'exit') {
      localStorage.removeItem(`sector-tail-draft-${serverId}`)
      onExitNavigate()
    } else if (confirmTarget) {
      closeFile(confirmTarget)
    }
    setConfirmTarget(null)
  }, [confirmTarget, serverId, onExitNavigate, closeFile])

  return {
    isSaving,
    showBackupModal,
    setShowBackupModal,
    pendingSavePath,
    setPendingSavePath,
    encodingTarget,
    setEncodingTarget,
    confirmTarget,
    setConfirmTarget,
    handleOpenFile,
    performSave,
    handleSaveRequest,
    handleConfirmBackupAndSave,
    handleSkipBackupAndSave,
    handleEncodingChange,
    handleEncodingConvert,
    handleCloseRequest,
    handleExitRequest,
    handleConfirmSaveAndClose,
    handleConfirmCloseWithoutSaving,
  }
}

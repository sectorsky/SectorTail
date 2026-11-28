'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook inspecting offline update zip files via drag-and-drop and client validation.
 * JA: ドラッグ＆ドロップされた手動更新zipファイルを事前検査・検証するカスタムフック。
 */

import { useCallback, useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { inspectSystemUpdateZip } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { SystemUpdateZipInspectResponse } from '@/types'

export interface ZipInspectionError {
  title: string
  detail: string
}

function classifyZipError(
  err: any,
  t: (key: string, params?: Record<string, string | number>) => string,
): ZipInspectionError {
  const status = err?.response?.status
  const rawDetail = extractErrorMessage(err, '', t)
  const lower = rawDetail.toLowerCase()

  if (status === 413 || lower.includes('maximum allowed size') || lower.includes('exceeds')) {
    return { title: t('update.zip.error_too_large'), detail: '' }
  }
  if (
    lower.includes('not a valid sectortail') ||
    lower.includes('missing required') ||
    lower.includes('app-info.json') ||
    lower.includes('unrecognized')
  ) {
    return { title: t('update.zip.error_not_sectortail'), detail: '' }
  }
  if (
    lower.includes('unsafe') ||
    lower.includes('symlink') ||
    lower.includes('symbolic link') ||
    lower.includes('traversal')
  ) {
    return { title: t('update.zip.error_unsafe'), detail: '' }
  }
  if (
    lower.includes('corrupt') ||
    lower.includes('not a valid zip') ||
    lower.includes('no valid files') ||
    lower.includes('empty')
  ) {
    return { title: t('update.zip.error_corrupt'), detail: '' }
  }
  return { title: t('update.zip.error_generic'), detail: rawDetail }
}

export function useManualZipInspect(isBusy: boolean) {
  const { t } = useI18n()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [dragging, setDragging] = useState(false)
  const [inspecting, setInspecting] = useState(false)
  const [selectedName, setSelectedName] = useState<string | null>(null)
  const [inspected, setInspected] = useState<SystemUpdateZipInspectResponse | null>(null)
  const [errorInfo, setErrorInfo] = useState<ZipInspectionError | null>(null)

  const handleFile = useCallback(
    async (file: File) => {
      setSelectedName(file.name)
      setInspected(null)
      setErrorInfo(null)

      if (!file.name.toLowerCase().endsWith('.zip')) {
        setErrorInfo({
          title: t('update.zip.invalid_extension'),
          detail: file.name,
        })
        return
      }

      setInspecting(true)
      try {
        const res = await inspectSystemUpdateZip(file)
        if (!res.valid) {
          setErrorInfo({
            title: t('update.zip.error_not_sectortail'),
            detail: file.name,
          })
          return
        }
        setInspected(res)
      } catch (err) {
        setErrorInfo(classifyZipError(err, t))
      } finally {
        setInspecting(false)
        if (fileInputRef.current) {
          fileInputRef.current.value = ''
        }
      }
    },
    [t],
  )

  const onInputChange = useCallback(
    (e: ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0]
      if (file) void handleFile(file)
    },
    [handleFile],
  )

  const onDragOver = useCallback(
    (e: DragEvent<HTMLDivElement>) => {
      e.preventDefault()
      if (!inspecting && !isBusy) setDragging(true)
    },
    [inspecting, isBusy],
  )

  const onDragLeave = useCallback(() => {
    setDragging(false)
  }, [])

  const onDrop = useCallback(
    (e: DragEvent<HTMLDivElement>) => {
      e.preventDefault()
      setDragging(false)
      if (inspecting || isBusy) return
      const file = e.dataTransfer.files?.[0]
      if (file) void handleFile(file)
    },
    [inspecting, isBusy, handleFile],
  )

  const openFileDialog = useCallback(() => {
    fileInputRef.current?.click()
  }, [])

  const clearSelection = useCallback(() => {
    setSelectedName(null)
    setInspected(null)
    setErrorInfo(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }, [])

  return {
    fileInputRef,
    dragging,
    inspecting,
    selectedName,
    inspected,
    errorInfo,
    onInputChange,
    onDragOver,
    onDragLeave,
    onDrop,
    openFileDialog,
    clearSelection,
  }
}

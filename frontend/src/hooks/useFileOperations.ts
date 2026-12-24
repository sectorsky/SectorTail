// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook handling file operations including creation, protected deletion, archiving, chmod, and progress uploads.
 * JA: ファイル作成、保護ファイル警告付き削除、圧縮/解凍、chmod、進捗付きアップロードを統括するカスタムフック。
 */

import { useState } from 'react'
import toast from 'react-hot-toast'

import {
  type ClipboardState,
  isProtectedServerPath,
  triggerBlobDownload,
  type UploadProgressState,
} from '@/hooks/fileOperationHelpers'
import { fileApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export { type ClipboardState, isProtectedServerPath, type UploadProgressState }

export function useFileOperations(
  serverId: string,
  t: (key: string, params?: Record<string, string | number>) => string,
  refresh: () => void,
  clearSelection: () => void,
) {
  const [clipboard, setClipboard] = useState<ClipboardState | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [pendingDeletePaths, setPendingDeletePaths] = useState<string[] | null>(null)
  const [uploadProgress, setUploadProgress] = useState<UploadProgressState | null>(null)

  const handleBatchDelete = (paths: string[]) => {
    if (!paths.length) return
    setPendingDeletePaths(paths)
  }

  const executeConfirmDelete = async () => {
    if (!pendingDeletePaths?.length) return
    setIsProcessing(true)
    try {
      await fileApi.batchDelete(serverId, pendingDeletePaths)
      toast.success(t('files.deleted'))
      setPendingDeletePaths(null)
      clearSelection()
      refresh()
    } catch {
      toast.error(t('files.delete_error'))
    } finally {
      setIsProcessing(false)
    }
  }

  const handleDownload = async (path: string) => {
    try {
      const { ticket } = await fileApi.requestDownloadTicket(serverId, path)
      window.location.assign(fileApi.buildTicketedUrl(serverId, ticket))
    } catch {
      toast.error(t('files.download_ticket_failed'))
    }
  }

  const handleBatchDownload = async (paths: string[]) => {
    if (paths.length === 1) {
      await handleDownload(paths[0])
      clearSelection()
      return
    }
    const tid = toast.loading(t('files.archiving'))
    try {
      const res = await fileApi.batchDownload(serverId, paths)
      triggerBlobDownload(res.data, 'selected_files.zip')
      toast.success(t('common.success'), { id: tid })
      clearSelection()
    } catch {
      toast.error(t('common.error'), { id: tid })
    }
  }

  const handleBatchCopy = (paths: string[]) => {
    setClipboard({ paths, type: 'copy' })
    toast.success(t('files.items_copied').replace('{count}', String(paths.length)))
    clearSelection()
  }

  const handleBatchMove = (paths: string[]) => {
    setClipboard({ paths, type: 'move' })
    toast.success(t('files.moving_mode').replace('{count}', String(paths.length)))
    clearSelection()
  }

  const handlePaste = async (currentPath: string) => {
    if (!clipboard) return
    setIsProcessing(true)
    try {
      if (clipboard.type === 'copy') {
        await fileApi.batchCopy(serverId, clipboard.paths, currentPath)
      } else {
        await fileApi.batchMove(serverId, clipboard.paths, currentPath)
        setClipboard(null)
      }
      toast.success(t('common.success'))
      refresh()
    } catch {
      toast.error(t('common.error'))
    } finally {
      setIsProcessing(false)
    }
  }

  const executeCompress = async (
    paths: string[],
    currentPath: string,
    destName: string,
    format: 'zip' | 'tar.gz' = 'zip',
  ): Promise<boolean> => {
    const destRel = currentPath ? `${currentPath}/${destName}` : destName
    const tid = toast.loading(t('files.archiving'))
    setIsProcessing(true)
    try {
      await fileApi.compress(serverId, paths, destRel, format)
      toast.success(t('common.success'), { id: tid })
      clearSelection()
      refresh()
      return true
    } catch {
      toast.error(t('common.error'), { id: tid })
      return false
    } finally {
      setIsProcessing(false)
    }
  }

  const executeExtract = async (path: string, destDir?: string): Promise<boolean> => {
    const tid = toast.loading(t('files.extracting'))
    setIsProcessing(true)
    try {
      await fileApi.extract(serverId, path, destDir)
      toast.success(t('files.extract_success'), { id: tid })
      refresh()
      return true
    } catch (err) {
      toast.error(extractErrorMessage(err, t('files.extract_error'), t), { id: tid })
      return false
    } finally {
      setIsProcessing(false)
    }
  }

  const handleBatchExtract = async (paths: string[]) => {
    if (!paths || paths.length === 0) return
    const tid = toast.loading(t('files.batch_extracting').replace('{count}', String(paths.length)))
    setIsProcessing(true)
    let successCount = 0
    const failed: string[] = []
    try {
      for (const p of paths) {
        try {
          await fileApi.extract(serverId, p)
          successCount += 1
        } catch {
          failed.push(p.split('/').pop() || p)
        }
      }
      if (failed.length === 0) {
        toast.success(t('files.batch_extract_success').replace('{count}', String(successCount)), { id: tid })
      } else {
        toast.error(
          t('files.batch_extract_partial')
            .replace('{success}', String(successCount))
            .replace('{failed}', String(failed.length)),
          { id: tid },
        )
      }
      clearSelection()
      refresh()
    } catch {
      toast.error(t('files.batch_extract_error'), { id: tid })
    } finally {
      setIsProcessing(false)
    }
  }

  const handleRename = async (oldPath: string, newName: string): Promise<boolean> => {
    setIsProcessing(true)
    try {
      await fileApi.rename(serverId, oldPath, newName)
      toast.success(t('common.success'))
      refresh()
      return true
    } catch (err) {
      toast.error(extractErrorMessage(err, t('files.rename_failed'), t))
      return false
    } finally {
      setIsProcessing(false)
    }
  }

  const executeCreateFile = async (currentPath: string, fileName: string): Promise<string | null> => {
    const rel = currentPath ? `${currentPath}/${fileName}` : fileName
    setIsProcessing(true)
    try {
      await fileApi.write(serverId, rel, '')
      toast.success(t('files.file_created'))
      refresh()
      return rel
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
      return null
    } finally {
      setIsProcessing(false)
    }
  }

  const executeCreateFolder = async (currentPath: string, folderName: string): Promise<boolean> => {
    const rel = currentPath ? `${currentPath}/${folderName}` : folderName
    setIsProcessing(true)
    try {
      await fileApi.mkdir(serverId, rel)
      toast.success(t('files.folder_created'))
      refresh()
      return true
    } catch {
      toast.error(t('files.folder_error'))
      return false
    } finally {
      setIsProcessing(false)
    }
  }

  const executeChmod = async (path: string, mode: string): Promise<boolean> => {
    setIsProcessing(true)
    try {
      await fileApi.chmod(serverId, path, mode)
      toast.success(t('files.chmod_success'))
      refresh()
      return true
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
      return false
    } finally {
      setIsProcessing(false)
    }
  }

  const handleUpload = async (files: FileList | File[], currentPath: string) => {
    if (files.length === 0) return
    const total = files.length
    const tid = toast.loading(t('files.uploading').replace('{name}', `${total} items`))
    try {
      for (let i = 0; i < total; i++) {
        const file = files[i]
        const relativePath = file.webkitRelativePath || file.name
        setUploadProgress({ current: i + 1, total, percent: 0, fileName: file.name })
        await fileApi.upload(serverId, file, currentPath, {
          relativePath,
          onUploadProgress: (pct) => {
            setUploadProgress({ current: i + 1, total, percent: pct, fileName: file.name })
          },
        })
      }
      toast.success(t('files.uploaded'), { id: tid })
      refresh()
    } catch {
      toast.error(t('files.upload_error'), { id: tid })
    } finally {
      setUploadProgress(null)
    }
  }

  return {
    clipboard,
    setClipboard,
    isProcessing,
    pendingDeletePaths,
    setPendingDeletePaths,
    uploadProgress,
    handleBatchDelete,
    executeConfirmDelete,
    handleDownload,
    handleBatchDownload,
    handleBatchCopy,
    handleBatchMove,
    handlePaste,
    executeCompress,
    executeExtract,
    handleBatchExtract,
    handleRename,
    executeCreateFile,
    executeCreateFolder,
    executeChmod,
    handleUpload,
  }
}

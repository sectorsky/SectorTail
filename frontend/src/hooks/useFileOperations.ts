/**
 * EN: Custom hook handling file operations including creation, deletion, renaming, archiving, and extraction.
 * JA: ファイルの作成、削除、改名、アーカイブ圧縮、および解凍操作を処理するカスタムフック。
 */

import { useState, useCallback } from 'react'
import { fileApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'

export interface ClipboardState {
  paths: string[]
  type: 'copy' | 'move'
}

export function useFileOperations(
  serverId: string,
  t: (key: string, params?: Record<string, string | number>) => string,
  refresh: () => void,
  clearSelection: () => void
) {
  const [clipboard, setClipboard] = useState<ClipboardState | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)

  const handleBatchDelete = async (paths: string[]) => {
    if (!confirm(t('files.batch_delete_confirm').replace('{count}', String(paths.length)))) return
    setIsProcessing(true)
    try {
      await fileApi.batchDelete(serverId, paths)
      toast.success(t('files.deleted'))
      clearSelection()
      refresh()
    } catch {
      toast.error(t('files.delete_error'))
    } finally {
      setIsProcessing(false)
    }
  }

  // EN: Request a short-lived single-use download ticket and navigate directly for large-file efficiency.
  // JA: 単体ファイルダウンロード時は短命・ワンタイムのチケットを発行してブラウザを直接遷移させる。
  const handleDownload = async (path: string) => {
    try {
      const { ticket } = await fileApi.requestDownloadTicket(serverId, path)
      window.location.assign(fileApi.buildTicketedUrl(serverId, ticket))
    } catch {
      toast.error(t('files.download_ticket_failed'))
    }
  }

  const handleBatchDownload = async (paths: string[]) => {
    // EN: Use ticketed browser navigation for single files; archive multi-file or directory selections on demand.
    // JA: 単体ファイルはチケット方式で直接取得し、複数ファイル・ディレクトリは ZIP アーカイブを Blob 取得する。
    if (paths.length === 1) {
      await handleDownload(paths[0])
      clearSelection()
      return
    }
    const tid = toast.loading(t('files.archiving'))
    try {
      const res = await fileApi.batchDownload(serverId, paths)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', paths.length === 1 && !paths[0].includes('/') ? paths[0].split('/').pop()! : 'selected_files.zip')
      document.body.appendChild(link)
      link.click()
      link.remove()
      setTimeout(() => window.URL.revokeObjectURL(url), 1000)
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
        setClipboard(null) // 移動完了後はクリップボードをクリア
      }
      toast.success(t('common.success'))
      refresh()
    } catch {
      toast.error(t('common.error'))
    } finally {
      setIsProcessing(false)
    }
  }

  const handleCompress = async (paths: string[], currentPath: string) => {
    const destName = prompt(t('files.archive_name_prompt'), 'archive.zip')
    if (!destName) return
    const destRel = currentPath ? `${currentPath}/${destName}` : destName
    const tid = toast.loading(t('files.archiving'))
    try {
      await fileApi.compress(serverId, paths, destRel)
      toast.success(t('common.success'), { id: tid })
      clearSelection()
      refresh()
    } catch {
      toast.error(t('common.error'), { id: tid })
    }
  }

  const handleExtract = async (path: string) => {
    const tid = toast.loading(t('files.extracting'))
    try {
      await fileApi.extract(serverId, path)
      toast.success(t('files.extract_success'), { id: tid })
      refresh()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('files.extract_error'), t), { id: tid })
    }
  }

  /**
   * EN: Sequentially extract multiple selected archives to prevent disk I/O saturation and OOM on constrained hosts.
   * JA: 低リソース環境でのI/O飽和やメモリ不足を防ぐため、選択中の複数アーカイブを逐次解凍する。
   */
  const handleBatchExtract = async (paths: string[]) => {
    if (!paths || paths.length === 0) return
    const tid = toast.loading(
      t('files.batch_extracting').replace('{count}', String(paths.length))
    )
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
        toast.success(
          t('files.batch_extract_success').replace('{count}', String(successCount)),
          { id: tid }
        )
      } else {
        // 一部失敗: 成功件数と失敗件数の両方をトースト表示
        toast.error(
          t('files.batch_extract_partial')
            .replace('{success}', String(successCount))
            .replace('{failed}', String(failed.length)),
          { id: tid }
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

  const handleRename = async (oldPath: string, newName: string) => {
    setIsProcessing(true)
    try {
      await fileApi.rename(serverId, oldPath, newName)
      toast.success(t('common.success'))
      refresh()
    } catch {
      toast.error(t('common.error'))
    } finally {
      setIsProcessing(false)
    }
  }

  const handleUpload = async (files: FileList | File[], currentPath: string) => {
    if (files.length === 0) return
    const tid = toast.loading(t('files.uploading').replace('{name}', `${files.length} items`))
    try {
      for (let i = 0; i < files.length; i++) {
        const file = files[i]
        // webkitRelativePath があればそれを使用し、なければファイル名のみ
        const relativePath = file.webkitRelativePath || file.name
        await fileApi.upload(serverId, file, currentPath)
      }
      toast.success(t('files.uploaded'), { id: tid })
      refresh()
    } catch {
      toast.error(t('files.upload_error'), { id: tid })
    }
  }

  return {
    clipboard,
    setClipboard,
    isProcessing,
    handleBatchDelete,
    handleDownload,
    handleBatchDownload,
    handleBatchCopy,
    handleBatchMove,
    handlePaste,
    handleCompress,
    handleExtract,
    handleBatchExtract,
    handleRename,
    handleUpload,
  }
}

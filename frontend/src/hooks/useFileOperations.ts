import { useState, useCallback } from 'react'
import { fileApi } from '@/lib/api'
import toast from 'react-hot-toast'

export interface ClipboardState {
  paths: string[]
  type: 'copy' | 'move'
}

export function useFileOperations(
  serverId: string,
  t: (key: string) => string,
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

  // [F-002] 単体ファイルの直接ダウンロード: 短命・ワンタイムのチケットを発行してから
  // ブラウザを直接遷移させる。axios blob 方式では大容量ファイルでメモリ負荷が高く、
  // URL クエリに JWT を載せる旧方式は漏えいリスクがあるため廃止。
  const handleDownload = async (path: string) => {
    try {
      const { ticket } = await fileApi.requestDownloadTicket(serverId, path)
      window.location.assign(fileApi.buildTicketedUrl(serverId, ticket))
    } catch {
      toast.error(t('files.download_ticket_failed'))
    }
  }

  const handleBatchDownload = async (paths: string[]) => {
    // [F-002] 単体ファイルはチケット方式のブラウザ直接遷移に切り替え (blob 不使用)。
    // 複数ファイル / ディレクトリは従来通りサーバー側で zip 化して blob 取得する。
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
    } catch {
      toast.error(t('files.extract_error'), { id: tid })
    }
  }

  /**
   * [改修①] 選択中の複数アーカイブを一括解凍する。
   *
   * バックエンドの `/files/{server_id}/extract` は 1 ファイル 1 リクエスト
   * 前提のため、フロント側で逐次呼び出す。並列化しないのは、
   *   ・大きな ZIP を同時展開するとディスク I/O が飽和する
   *   ・Termux など弱いホストで OOM を誘発する可能性がある
   * ため。1 件でも失敗した場合は完了トーストを失敗扱いにしつつ、
   * 途中まで解凍された分は反映するため refresh() は必ず呼ぶ。
   *
   * 呼び出し元は「全パスが解凍可能拡張子であること」を areAllExtractable()
   * で保証済みだが、防御的にここでも空チェックを行う。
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

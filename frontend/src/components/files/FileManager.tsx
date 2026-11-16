'use client'

/**
 * EN: Main server filesystem manager managing uploads, downloads, sorting, and directory navigation.
 * JA: アップロード、ダウンロード、並び替え、およびディレクトリ探索を管理するファイルマネージャー本体。
 */

import { useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { FileItem } from '@/types'
import { useFileManager } from '@/hooks/useFileManager'
import { useFileSelection } from '@/hooks/useFileSelection'
import { useFileOperations } from '@/hooks/useFileOperations'
import { useAppSettings } from '@/contexts/SettingsContext'
// EN: UI display control based on granular file permissions (read / write / delete).
// JA: 機能単位ファイル権限（read / write / delete）による UI 表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { fileApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { AnimatePresence } from 'framer-motion'
import { toastWarning } from '@/components/icons/yumekawaToast'

import FileBreadcrumbs from './FileBreadcrumbs'
import FileToolbar from './FileToolbar'
import FileList from './FileList'
import FileActionBar from './FileActionBar'
import FileContextMenu, { ContextMenuState } from './FileContextMenu'
import RenameModal from './RenameModal'
// EN: Inter-server file transfer modal triggered via context menu or batch actions.
// JA: 右クリック・一括操作メニューから起動するサーバー間転送モーダル。
import TransferModal from './TransferModal'

interface Props {
  serverId: string
  serverName: string
  t: (key: string) => string
}

const EDITABLE_EXTS = new Set(['txt','json','yml','yaml','properties','cfg','conf','xml','toml','ini','md','sh','bat','log','py','js','ts'])
function isEditable(name: string) { return EDITABLE_EXTS.has(name.split('.').pop()?.toLowerCase() || '') }

export default function FileManager({ serverId, serverName, t }: Props) {
  const router = useRouter()
  const { formatDateTZ } = useAppSettings()
  // EN: Check server-scoped file permissions for UI controls (backend `_check_file_perm` enforces authoritatively).
  // JA: 対象サーバー単位のファイル操作権限を判定する (最終認可はバックエンド `_check_file_perm` で実施)。
  const { hasServerPermission } = useAuth()
  const canWrite  = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)
  const {
    items, currentPath, loading, viewMode, setViewMode,
    sortKey, sortDirection, handleSort, loadDir
  } = useFileManager(serverId, t)

  const { selectedPaths, toggleSelection, clearSelection, selectAll } = useFileSelection(items)

  const {
    clipboard, isProcessing, handleBatchDelete, handleBatchDownload,
    handleBatchCopy, handleBatchMove, handlePaste, handleCompress,
    handleExtract, handleBatchExtract, handleRename, handleUpload
  } = useFileOperations(serverId, t, () => loadDir(), clearSelection)

  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null)
  const [renameTarget, setRenameTarget] = useState<FileItem | null>(null)
  // EN: Visibility and target paths for the inter-server transfer modal.
  // JA: サーバー間転送モーダルの表示状態と転送対象パス一覧。
  const [transferPaths, setTransferPaths] = useState<string[] | null>(null)

  const handleContextMenuAction = (action: string, item: FileItem) => {
    const paths = selectedPaths.has(item.path) ? Array.from(selectedPaths) :[item.path]

    switch (action) {
      case 'open':
        if (item.is_dir) loadDir(item.path)
        else if (isEditable(item.name)) openEditor(item.path)
        else toastWarning(t('files.not_text_file').replace('{name}', item.name))
        break
      case 'rename':
        setRenameTarget(item)
        break
      case 'copy':
        handleBatchCopy(paths)
        break
      case 'move':
        handleBatchMove(paths)
        break
      case 'paste':
        handlePaste(item.path)
        break
      case 'compress':
        handleCompress(paths, currentPath)
        break
      case 'extract':
        handleExtract(item.path)
        break
      case 'download':
        handleBatchDownload(paths)
        break
      case 'delete':
        handleBatchDelete(paths)
        break
      // EN: Inter-server transfer targets either the right-clicked item or the entire multi-selection.
      // JA: サーバー間転送の対象は右クリック項目または選択済み一括パスとする。
      case 'transfer':
        setTransferPaths(paths)
        break
    }
  }

  const openEditor = (path: string) => {
    // 新しいエディタページへ遷移
    router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(path)}`)
  }

  const handleNewFolder = async () => {
    // EN: Require `server.file.write` permission before prompting for folder creation (fail-safe).
    // JA: `server.file.write` 権限を持たない場合は処理を中断する (fail-safe)。
    if (!canWrite) return
    const name = prompt(t('files.folder_placeholder'))
    if (!name) return
    const path = currentPath ? `${currentPath}/${name}` : name
    try {
      await fileApi.mkdir(serverId, path)
      toast.success(t('files.folder_created'))
      loadDir()
    } catch {
      toast.error(t('files.folder_error'))
    }
  }

  const handleItemClick = (item: FileItem) => {
    if (item.is_dir) {
      loadDir(item.path)
      clearSelection()
    } else if (isEditable(item.name)) {
      openEditor(item.path)
    } else {
      toastWarning(t('files.not_text_file').replace('{name}', item.name))
    }
  }

  return (
    <div className="space-y-4 relative pb-24">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <FileBreadcrumbs
          serverName={serverName}
          currentPath={currentPath}
          onNavigate={(p) => { loadDir(p); clearSelection() }}
          t={t}
        />
        <FileToolbar
          canWrite={canWrite}
          viewMode={viewMode}
          onViewModeChange={setViewMode}
          onNewFolder={handleNewFolder}
          onUpload={(files) => handleUpload(files, currentPath)}
          onRefresh={() => loadDir()}
          loading={loading || isProcessing}
          clipboard={clipboard}
          onPaste={() => handlePaste(currentPath)}
          t={t}
        />
      </div>

      <FileList
        items={items}
        viewMode={viewMode}
        sortKey={sortKey}
        sortDirection={sortDirection}
        onSort={handleSort}
        selectedPaths={selectedPaths}
        onToggleSelect={toggleSelection}
        onContextMenu={(x, y, item) => setContextMenu({ x, y, item })}
        onItemClick={handleItemClick}
        // EN: Enable drag-and-drop upload only when `server.file.write` is granted.
        // JA: D&D アップロードは `server.file.write` 権限保持時のみ有効化する。
        onDrop={canWrite ? (files) => handleUpload(files, currentPath) : (() => {})}
        formatDate={(ts) => formatDateTZ(new Date(ts * 1000).toISOString())}
        t={t}
      />

      <FileActionBar
        canWrite={canWrite}
        canDelete={canDelete}
        selectedPaths={Array.from(selectedPaths)}
        onClearSelection={clearSelection}
        onBatchDelete={() => handleBatchDelete(Array.from(selectedPaths))}
        onBatchDownload={() => handleBatchDownload(Array.from(selectedPaths))}
        onBatchCopy={() => handleBatchCopy(Array.from(selectedPaths))}
        onBatchMove={() => handleBatchMove(Array.from(selectedPaths))}
        onBatchCompress={() => handleCompress(Array.from(selectedPaths), currentPath)}
        // 一括解凍を FileActionBar から呼び出せるよう配線。
        // 実際の表示可否 (areAllExtractable) は FileActionBar 内部で判定する。
        onBatchExtract={() => handleBatchExtract(Array.from(selectedPaths))}
        // EN: Inter-server transfer invoked from the batch selection toolbar.
        // JA: 一括選択ツールバーからのサーバー間転送呼び出し。
        onTransfer={() => setTransferPaths(Array.from(selectedPaths))}
        t={t}
      />

      <FileContextMenu
        canWrite={canWrite}
        canDelete={canDelete}
        state={contextMenu}
        onClose={() => setContextMenu(null)}
        onAction={handleContextMenuAction}
        canPaste={clipboard !== null}
        t={t}
      />

      <AnimatePresence>
        {renameTarget && (
          <RenameModal
            initialName={renameTarget.name}
            onRename={(newName) => handleRename(renameTarget.path, newName)}
            onClose={() => setRenameTarget(null)}
            t={t}
          />
        )}
      </AnimatePresence>

      {/* EN: Cross-server transfer modal dialog. JA: サーバー間転送モーダルダイアログ。 */}
      <AnimatePresence>
        {transferPaths && transferPaths.length > 0 && (
          <TransferModal
            sourceServerId={serverId}
            sourceServerName={serverName}
            paths={transferPaths}
            onClose={() => setTransferPaths(null)}
            onStarted={() => { clearSelection(); loadDir() }}
            t={t}
          />
        )}
      </AnimatePresence>
    </div>
  )
}

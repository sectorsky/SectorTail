'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File manager of one server. Row menus, right-click, and the selection bar all offer the same actions.
 * JA: サーバーのファイル管理。行のメニュー、右クリック、選択中の操作バーで、同じ操作を使える。
 */
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { useRouter } from 'next/navigation'
import { ArrowLeftRight, ClipboardPaste, Copy, Download, FileArchive, FolderOpen, MoveRight, PackageOpen, PencilLine, Shield, Trash2, Type } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { toastWarning } from '@/components/icons/yumekawaToast'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useFileManager } from '@/hooks/useFileManager'
import { isProtectedServerPath, useFileOperations } from '@/hooks/useFileOperations'
import { useFileSelection } from '@/hooks/useFileSelection'
import { areAllExtractable, isExtractableArchive } from '@/lib/archiveUtils'
import { isEditableFile } from '@/lib/fileTypes'
import { PERM } from '@/lib/permissions'
import { fileUploads, type ServerUpload } from '@/lib/upload/fileUploads'
import type { UploadSource } from '@/lib/upload/sourceFiles'
import type { FileItem } from '@/types'
import FileActionBar from './FileActionBar'
import FileBreadcrumbs from './FileBreadcrumbs'
import FileContextMenu from './FileContextMenu'
import FileInputModal, { type FileInputModalConfig } from './FileInputModal'
import FileList from './FileList'
import FileToolbar from './FileToolbar'
import TransferModal from './TransferModal'
import FileUploadList from './uploads/FileUploadList'

interface Props {
  serverId: string
  serverName: string
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function FileManager({ serverId, serverName, t }: Props) {
  const router = useRouter()
  const { formatDateTZ } = useAppSettings()
  const { hasServerPermission } = useAuth()
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)

  const files = useFileManager(serverId, t)
  const { items, currentPath, activeSearch, loading, loadDir, runSearch } = files
  const { selectedPaths, toggleSelection, clearSelection, selectAll } = useFileSelection(items)
  const reload = () => void (activeSearch ? runSearch(activeSearch) : loadDir())
  const ops = useFileOperations(serverId, t, reload, clearSelection)

  const [resuming, setResuming] = useState<ServerUpload | null>(null)
  const send = (source: UploadSource) => {
    void fileUploads.start(serverId, serverName, currentPath, source, resuming)
    setResuming(null)
  }
  // EN: Show the new files as soon as they are in place. JA: 配置が終わったら、すぐに新しいファイルを表示する。
  useSyncExternalStore(fileUploads.subscribe, fileUploads.getVersion, () => 0)
  const placed = fileUploads.into(serverId).filter((upload) => upload.getState().phase === 'sent').map((upload) => upload.key).join()
  const reloadRef = useRef(reload)
  useEffect(() => { reloadRef.current = reload })
  useEffect(() => { if (placed) reloadRef.current() }, [placed])

  const [contextMenu, setContextMenu] = useState<{ x: number; y: number; item: FileItem } | null>(null)
  const [transferPaths, setTransferPaths] = useState<string[] | null>(null)
  const [input, setInput] = useState<FileInputModalConfig | null>(null)

  const openEditor = (path: string) => router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(path)}`)
  const goTo = (path: string) => {
    void loadDir(path)
    clearSelection()
  }
  const openItem = (item: FileItem) => {
    if (item.is_dir) goTo(item.path)
    else if (isEditableFile(item.name)) openEditor(item.path)
    else toastWarning(t('files.not_text_file', { name: item.name }))
  }

  /** EN: Actions that work on one or many paths. JA: 1 件でも複数でも使える操作。 */
  const batchActions = (paths: string[]) => ({
    download: { key: 'download', label: t('files.download'), icon: Download, onSelect: () => void ops.handleBatchDownload(paths) },
    delete: { key: 'delete', label: t('files.delete'), icon: Trash2, danger: true, onSelect: () => ops.handleBatchDelete(paths), hidden: !canDelete },
    copy: { key: 'copy', label: t('files.copy'), icon: Copy, onSelect: () => ops.handleBatchCopy(paths), hidden: !canWrite },
    move: { key: 'move', label: t('files.move'), icon: MoveRight, onSelect: () => ops.handleBatchMove(paths), hidden: !canWrite },
    transfer: { key: 'transfer', label: t('transfer.menu_label'), icon: ArrowLeftRight, onSelect: () => setTransferPaths(paths) },
    compress: { key: 'compress', label: t('files.archive'), icon: FileArchive, onSelect: () => setInput({ mode: 'compress', paths, currentPath }), hidden: !canWrite },
  }) satisfies Record<string, ActionMenuItem>

  const menuItemsFor = (item: FileItem): ActionMenuItem[] => {
    // EN: The menu of a selected row acts on the whole selection. JA: 選択中の行のメニューは、選択した全部を対象にする。
    const batch = batchActions(selectedPaths.has(item.path) ? Array.from(selectedPaths) : [item.path])
    return [
      { key: 'open', label: t(item.is_dir ? 'files.open' : 'files.edit'), icon: item.is_dir ? FolderOpen : PencilLine, onSelect: () => openItem(item), hidden: !item.is_dir && !isEditableFile(item.name) },
      { ...batch.download, label: t(item.is_dir ? 'files.download_zip' : 'files.download') },
      { key: 'rename', label: t('files.rename'), icon: Type, onSelect: () => setInput({ mode: 'rename', path: item.path, name: item.name }), hidden: !canWrite },
      batch.copy,
      batch.move,
      { key: 'paste', label: t('files.paste_into'), icon: ClipboardPaste, onSelect: () => void ops.handlePaste(item.path), hidden: !canWrite || !ops.clipboard || !item.is_dir },
      batch.transfer,
      batch.compress,
      { key: 'extract', label: t('files.extract'), icon: PackageOpen, onSelect: () => setInput({ mode: 'extract', path: item.path }), hidden: !canWrite || !isExtractableArchive(item.name) },
      { key: 'chmod', label: t('files.chmod'), icon: Shield, onSelect: () => setInput({ mode: 'chmod', path: item.path }), hidden: !canWrite },
      batch.delete,
    ]
  }

  const selection = Array.from(selectedPaths)
  const selectionActions = batchActions(selection)

  const submitInput = async (value: string, extra?: { format?: 'zip' | 'tar.gz' }) => {
    if (!input) return
    let done: boolean | string | null
    if (input.mode === 'new_folder') done = await ops.executeCreateFolder(input.currentPath, value)
    else if (input.mode === 'compress') done = await ops.executeCompress(input.paths, input.currentPath, value, extra?.format ?? 'zip')
    else if (input.mode === 'extract') done = await ops.executeExtract(input.path, value || undefined)
    else if (input.mode === 'chmod') done = await ops.executeChmod(input.path, value)
    else if (input.mode === 'rename') done = await ops.handleRename(input.path, value)
    else {
      const created = await ops.executeCreateFile(input.currentPath, value)
      if (created && isEditableFile(value)) openEditor(created)
      done = created
    }
    if (done) setInput(null)
  }

  const deleting = ops.pendingDeletePaths ?? []

  return (
    <div className="space-y-4 pb-24">
      <FileToolbar
        canWrite={canWrite}
        viewMode={files.viewMode}
        onViewModeChange={files.setViewMode}
        sortKey={files.sortKey}
        onSort={files.handleSort}
        onNewFile={() => setInput({ mode: 'new_file', currentPath })}
        onNewFolder={() => setInput({ mode: 'new_folder', currentPath })}
        onUpload={send}
        onRefresh={reload}
        loading={loading || ops.isProcessing}
        clipboard={ops.clipboard}
        onPaste={() => void ops.handlePaste(currentPath)}
        searchQuery={files.searchQuery}
        onSearchQueryChange={files.setSearchQuery}
        onSearchSubmit={(query) => void runSearch(query)}
        t={t}
      />
      {canWrite && <FileUploadList serverId={serverId} serverName={serverName} resuming={resuming} onResume={setResuming} />}
      {activeSearch ? (
        <div className="flex flex-wrap items-center gap-x-4 text-sm font-bold text-gray-700 dark:text-gray-100">
          <p role="status">{t('files.search_results_banner', { query: activeSearch, count: items.length })}</p>
          <button type="button" onClick={() => { files.setSearchQuery(''); void loadDir(currentPath) }} className="min-h-10 text-blue-600 hover:underline dark:text-dream-neon-blue">{t('files.clear_search')}</button>
        </div>
      ) : (
        <FileBreadcrumbs serverName={serverName} currentPath={currentPath} label={t('files.location')} onNavigate={goTo} />
      )}

      <FileList
        items={items}
        loading={loading}
        emptyText={t(activeSearch ? 'files.no_match' : 'files.empty_dir')}
        viewMode={files.viewMode}
        sortKey={files.sortKey}
        sortDirection={files.sortDirection}
        onSort={files.handleSort}
        selectedPaths={selectedPaths}
        onToggleSelect={toggleSelection}
        onSelectAll={selectAll}
        onClearSelection={clearSelection}
        menuItemsFor={menuItemsFor}
        onContextMenu={(x, y, item) => setContextMenu({ x, y, item })}
        onOpen={openItem}
        onDrop={canWrite ? send : undefined}
        formatDate={(ts) => formatDateTZ(new Date(ts * 1000).toISOString())}
        t={t}
      />

      <FileActionBar
        count={selection.length}
        onClear={clearSelection}
        actions={[
          selectionActions.download,
          selectionActions.delete,
          selectionActions.copy,
          selectionActions.move,
          selectionActions.transfer,
          selectionActions.compress,
          { key: 'extract', label: t('files.extract'), icon: PackageOpen, onSelect: () => void ops.handleBatchExtract(selection), hidden: !canWrite || !areAllExtractable(selection) },
        ]}
        t={t}
      />
      {contextMenu && <FileContextMenu title={contextMenu.item.name} x={contextMenu.x} y={contextMenu.y} items={menuItemsFor(contextMenu.item)} onClose={() => setContextMenu(null)} />}
      {input && <FileInputModal config={input} busy={ops.isProcessing} t={t} onClose={() => setInput(null)} onSubmit={submitInput} />}
      {transferPaths && transferPaths.length > 0 && (
        <TransferModal sourceServerId={serverId} sourceServerName={serverName} paths={transferPaths} onClose={() => setTransferPaths(null)} onStarted={() => { clearSelection(); void loadDir() }} t={t} />
      )}
      <ConfirmActionModal
        open={deleting.length > 0}
        tone="danger"
        title={t('files.confirm_delete_title', { count: deleting.length })}
        description={t(isProtectedServerPath(deleting) ? 'files.confirm_delete_protected_desc' : 'files.batch_delete_confirm', { count: deleting.length })}
        details={deleting.slice(0, 5)}
        confirmLabel={t('common.delete')}
        loading={ops.isProcessing}
        onCancel={() => ops.setPendingDeletePaths(null)}
        onConfirm={ops.executeConfirmDelete}
      />
    </div>
  )
}

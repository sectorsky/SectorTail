'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Main server filesystem manager managing navigation, search, uploads, downloads, chmod, and modals.
 * JA: ディレクトリ移動、検索、アップロード、ダウンロード、chmod、および確認モーダルを統括するファイルマネージャー本体。
 */

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { AnimatePresence } from 'framer-motion'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { toastWarning } from '@/components/icons/yumekawaToast'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useFileManager } from '@/hooks/useFileManager'
import { isProtectedServerPath, useFileOperations } from '@/hooks/useFileOperations'
import { useFileSelection } from '@/hooks/useFileSelection'
import { PERM } from '@/lib/permissions'
import { FileItem } from '@/types'

import FileActionBar from './FileActionBar'
import FileBreadcrumbs from './FileBreadcrumbs'
import FileContextMenu, { ContextMenuState } from './FileContextMenu'
import FileInputModal, { type FileInputModalConfig } from './FileInputModal'
import FileList from './FileList'
import FileToolbar from './FileToolbar'
import RenameModal from './RenameModal'
import TransferModal from './TransferModal'

interface Props {
  serverId: string
  serverName: string
  t: (key: string, params?: Record<string, string | number>) => string
}

const EDITABLE_EXTS = new Set(['txt', 'json', 'yml', 'yaml', 'properties', 'cfg', 'conf', 'xml', 'toml', 'ini', 'md', 'sh', 'bat', 'log', 'py', 'js', 'ts'])
function isEditable(name: string) { return EDITABLE_EXTS.has(name.split('.').pop()?.toLowerCase() || '') }

export default function FileManager({ serverId, serverName, t }: Props) {
  const router = useRouter()
  const { formatDateTZ } = useAppSettings()
  const { hasServerPermission } = useAuth()
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)

  const {
    items, currentPath, searchQuery, setSearchQuery, activeSearch, loading, viewMode, setViewMode,
    sortKey, sortDirection, handleSort, loadDir, runSearch,
  } = useFileManager(serverId, t)

  const { selectedPaths, toggleSelection, clearSelection, selectAll } = useFileSelection(items)

  const ops = useFileOperations(serverId, t, () => {
    if (activeSearch) void runSearch(activeSearch)
    else void loadDir()
  }, clearSelection)

  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null)
  const [renameTarget, setRenameTarget] = useState<FileItem | null>(null)
  const [transferPaths, setTransferPaths] = useState<string[] | null>(null)
  const [inputModal, setInputModal] = useState<FileInputModalConfig | null>(null)

  const openEditor = (path: string) => {
    router.push(`/servers/${serverId}/edit?file=${encodeURIComponent(path)}`)
  }

  const handleContextMenuAction = (action: string, item: FileItem) => {
    const paths = selectedPaths.has(item.path) ? Array.from(selectedPaths) : [item.path]

    switch (action) {
      case 'open':
        if (item.is_dir) {
          void loadDir(item.path)
          clearSelection()
        } else if (isEditable(item.name)) {
          openEditor(item.path)
        } else {
          toastWarning(t('files.not_text_file').replace('{name}', item.name))
        }
        break
      case 'rename':
        setRenameTarget(item)
        break
      case 'chmod':
        setInputModal({ mode: 'chmod', path: item.path })
        break
      case 'copy':
        ops.handleBatchCopy(paths)
        break
      case 'move':
        ops.handleBatchMove(paths)
        break
      case 'paste':
        void ops.handlePaste(item.path)
        break
      case 'compress':
        setInputModal({ mode: 'compress', paths, currentPath })
        break
      case 'extract':
        setInputModal({ mode: 'extract', path: item.path })
        break
      case 'download':
        void ops.handleBatchDownload(paths)
        break
      case 'delete':
        ops.handleBatchDelete(paths)
        break
      case 'transfer':
        setTransferPaths(paths)
        break
    }
  }

  const handleItemClick = (item: FileItem) => {
    if (item.is_dir) {
      void loadDir(item.path)
      clearSelection()
    } else if (isEditable(item.name)) {
      openEditor(item.path)
    } else {
      toastWarning(t('files.not_text_file').replace('{name}', item.name))
    }
  }

  const handleInputModalSubmit = async (val: string, extra?: { format?: 'zip' | 'tar.gz' }) => {
    if (!inputModal) return
    if (inputModal.mode === 'new_folder') {
      if (await ops.executeCreateFolder(inputModal.currentPath, val)) setInputModal(null)
    } else if (inputModal.mode === 'new_file') {
      const created = await ops.executeCreateFile(inputModal.currentPath, val)
      if (created) {
        setInputModal(null)
        if (isEditable(val)) openEditor(created)
      }
    } else if (inputModal.mode === 'compress') {
      if (await ops.executeCompress(inputModal.paths, inputModal.currentPath, val, extra?.format ?? 'zip')) {
        setInputModal(null)
      }
    } else if (inputModal.mode === 'extract') {
      if (await ops.executeExtract(inputModal.path, val || undefined)) setInputModal(null)
    } else if (inputModal.mode === 'chmod') {
      if (await ops.executeChmod(inputModal.path, val)) setInputModal(null)
    }
  }

  const hasProtectedTarget = Boolean(ops.pendingDeletePaths && isProtectedServerPath(ops.pendingDeletePaths))

  return (
    <div className="relative space-y-4 pb-24 md:pb-20">
      <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <FileBreadcrumbs
          serverName={serverName}
          currentPath={currentPath}
          onNavigate={(p) => { void loadDir(p); clearSelection() }}
        />
        <FileToolbar
          canWrite={canWrite}
          viewMode={viewMode}
          onViewModeChange={setViewMode}
          onNewFile={() => canWrite && setInputModal({ mode: 'new_file', currentPath })}
          onNewFolder={() => canWrite && setInputModal({ mode: 'new_folder', currentPath })}
          onUpload={(files) => void ops.handleUpload(files, currentPath)}
          onRefresh={() => (activeSearch ? void runSearch(activeSearch) : void loadDir())}
          loading={loading || ops.isProcessing}
          clipboard={ops.clipboard}
          onPaste={() => void ops.handlePaste(currentPath)}
          searchQuery={searchQuery}
          onSearchQueryChange={setSearchQuery}
          onSearchSubmit={(q) => void runSearch(q)}
          uploadProgress={ops.uploadProgress}
          t={t}
        />
      </div>

      {activeSearch && (
        <div className="flex items-center justify-between rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 px-4 py-2 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300">
          <span>{t('files.search_results_banner', { query: activeSearch, count: items.length })}</span>
          <button type="button" onClick={() => { setSearchQuery(''); void loadDir(currentPath) }} className="text-blue-600 hover:underline dark:text-dream-neon-blue">
            {t('files.clear_search')}
          </button>
        </div>
      )}

      <FileList
        items={items}
        viewMode={viewMode}
        sortKey={sortKey}
        sortDirection={sortDirection}
        onSort={handleSort}
        selectedPaths={selectedPaths}
        onToggleSelect={toggleSelection}
        onSelectAll={selectAll}
        onClearSelection={clearSelection}
        onContextMenu={(x, y, item) => setContextMenu({ x, y, item })}
        onItemClick={handleItemClick}
        onDrop={canWrite ? (files) => void ops.handleUpload(files, currentPath) : () => {}}
        formatDate={(ts) => formatDateTZ(new Date(ts * 1000).toISOString())}
        t={t}
      />

      <FileActionBar
        canWrite={canWrite}
        canDelete={canDelete}
        selectedPaths={Array.from(selectedPaths)}
        onClearSelection={clearSelection}
        onBatchDelete={() => ops.handleBatchDelete(Array.from(selectedPaths))}
        onBatchDownload={() => void ops.handleBatchDownload(Array.from(selectedPaths))}
        onBatchCopy={() => ops.handleBatchCopy(Array.from(selectedPaths))}
        onBatchMove={() => ops.handleBatchMove(Array.from(selectedPaths))}
        onBatchCompress={() => setInputModal({ mode: 'compress', paths: Array.from(selectedPaths), currentPath })}
        onBatchExtract={() => void ops.handleBatchExtract(Array.from(selectedPaths))}
        onTransfer={() => setTransferPaths(Array.from(selectedPaths))}
        t={t}
      />

      <FileContextMenu
        canWrite={canWrite}
        canDelete={canDelete}
        state={contextMenu}
        onClose={() => setContextMenu(null)}
        onAction={handleContextMenuAction}
        canPaste={ops.clipboard !== null}
        t={t}
      />

      <AnimatePresence>
        {renameTarget && (
          <RenameModal
            initialName={renameTarget.name}
            onRename={(newName) => ops.handleRename(renameTarget.path, newName)}
            onClose={() => setRenameTarget(null)}
            t={t}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {transferPaths && transferPaths.length > 0 && (
          <TransferModal
            sourceServerId={serverId}
            sourceServerName={serverName}
            paths={transferPaths}
            onClose={() => setTransferPaths(null)}
            onStarted={() => { clearSelection(); void loadDir() }}
            t={t}
          />
        )}
      </AnimatePresence>

      <FileInputModal
        config={inputModal}
        busy={ops.isProcessing}
        t={t}
        onClose={() => setInputModal(null)}
        onSubmit={handleInputModalSubmit}
      />

      <ConfirmActionModal
        open={Boolean(ops.pendingDeletePaths?.length)}
        tone="danger"
        title={t('files.confirm_delete_title', { count: ops.pendingDeletePaths?.length ?? 0 })}
        description={
          hasProtectedTarget
            ? t('files.confirm_delete_protected_desc', { count: ops.pendingDeletePaths?.length ?? 0 })
            : t('files.batch_delete_confirm', { count: ops.pendingDeletePaths?.length ?? 0 })
        }
        confirmLabel={t('common.delete')}
        loading={ops.isProcessing}
        onCancel={() => ops.setPendingDeletePaths(null)}
        onConfirm={ops.executeConfirmDelete}
      />
    </div>
  )
}

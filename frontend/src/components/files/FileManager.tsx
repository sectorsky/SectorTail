import { useState, useCallback } from 'react'
import { FileItem } from '@/types'
import { useFileManager } from '@/hooks/useFileManager'
import { useFileSelection } from '@/hooks/useFileSelection'
import { useFileOperations } from '@/hooks/useFileOperations'
import { useAppSettings } from '@/contexts/SettingsContext'
import { fileApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { AnimatePresence } from 'framer-motion'

import FileBreadcrumbs from './FileBreadcrumbs'
import FileToolbar from './FileToolbar'
import FileList from './FileList'
import FileActionBar from './FileActionBar'
import FileContextMenu, { ContextMenuState } from './FileContextMenu'
import RenameModal from './RenameModal'
import FileEditorModal from './FileEditorModal'

interface Props {
  serverId: string
  serverName: string
  t: (key: string) => string
}

const EDITABLE_EXTS = new Set(['txt','json','yml','yaml','properties','cfg','conf','xml','toml','ini','md','sh','bat','log','py','js','ts'])
function isEditable(name: string) { return EDITABLE_EXTS.has(name.split('.').pop()?.toLowerCase() || '') }

export default function FileManager({ serverId, serverName, t }: Props) {
  const { formatDateTZ } = useAppSettings()
  const {
    items, currentPath, loading, viewMode, setViewMode,
    sortKey, sortDirection, handleSort, loadDir
  } = useFileManager(serverId, t)

  const { selectedPaths, toggleSelection, clearSelection, selectAll } = useFileSelection(items)

  const {
    clipboard, isProcessing, handleBatchDelete, handleBatchDownload,
    handleBatchCopy, handleBatchMove, handlePaste, handleCompress,
    handleExtract, handleRename, handleUpload
  } = useFileOperations(serverId, t, () => loadDir(), clearSelection)

  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null)
  const [renameTarget, setRenameTarget] = useState<FileItem | null>(null)
  const [editingFile, setEditingFile] = useState<{ path: string; content: string } | null>(null)

  const handleContextMenuAction = (action: string, item: FileItem) => {
    const paths = selectedPaths.has(item.path) ? Array.from(selectedPaths) : [item.path]

    switch (action) {
      case 'open':
        if (item.is_dir) loadDir(item.path)
        else if (isEditable(item.name)) openEditor(item.path)
        else toast(t('files.not_text_file').replace('{name}', item.name), { icon: '⚠️' })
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
    }
  }

  const openEditor = async (path: string) => {
    const tid = toast.loading(t('common.loading'))
    try {
      const res = await fileApi.read(serverId, path)
      setEditingFile({ path, content: res.data.content })
      toast.dismiss(tid)
    } catch {
      toast.error(t('files.open_error'), { id: tid })
    }
  }

  const saveEditor = async (content: string) => {
    if (!editingFile) return
    try {
      await fileApi.write(serverId, editingFile.path, content)
      toast.success(t('files.saved'))
    } catch {
      toast.error(t('files.save_error'))
    }
  }

  const handleNewFolder = async () => {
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
      toast(t('files.not_text_file').replace('{name}', item.name), { icon: '⚠️' })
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
        onDrop={(files) => handleUpload(files, currentPath)}
        formatDate={(ts) => formatDateTZ(new Date(ts * 1000).toISOString())}
        t={t}
      />

      <FileActionBar
        selectedPaths={Array.from(selectedPaths)}
        onClearSelection={clearSelection}
        onBatchDelete={() => handleBatchDelete(Array.from(selectedPaths))}
        onBatchDownload={() => handleBatchDownload(Array.from(selectedPaths))}
        onBatchCopy={() => handleBatchCopy(Array.from(selectedPaths))}
        onBatchMove={() => handleBatchMove(Array.from(selectedPaths))}
        onBatchCompress={() => handleCompress(Array.from(selectedPaths), currentPath)}
        t={t}
      />

      <FileContextMenu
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
        {editingFile && (
          <FileEditorModal
            path={editingFile.path}
            initialContent={editingFile.content}
            onSave={saveEditor}
            onClose={() => setEditingFile(null)}
            t={t}
          />
        )}
      </AnimatePresence>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One row above the file list: search, sending files, and the rest in a menu.
 * JA: ファイル一覧の上に置く 1 行の操作バー。検索と、ファイルを送る操作。ほかはメニューに置く。
 */
import { useRef } from 'react'
import toast from 'react-hot-toast'
import { ArrowDownAZ, CalendarClock, ClipboardPaste, FilePlus, FolderPlus, FolderUp, LayoutGrid, List, RefreshCw, Scale, Search, Shapes, Table, Upload } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { INPUT_CLASS } from '@/components/ui/Field'
import type { SortKey, ViewMode } from '@/hooks/useFileManager'
import type { ClipboardState } from '@/hooks/useFileOperations'
import type { DirectoryHandle, UploadSource } from '@/lib/upload/sourceFiles'
import { cn } from '@/lib/utils'

interface Props {
  viewMode: ViewMode
  onViewModeChange: (mode: ViewMode) => void
  sortKey: SortKey
  onSort: (key: SortKey) => void
  onNewFile: () => void
  onNewFolder: () => void
  onUpload: (source: UploadSource) => void
  onRefresh: () => void
  loading: boolean
  clipboard: ClipboardState | null
  onPaste: () => void
  searchQuery: string
  onSearchQueryChange: (q: string) => void
  onSearchSubmit: (q: string) => void
  canWrite: boolean
  t: (key: string, params?: Record<string, string | number>) => string
}

const VIEWS = [['table', Table], ['list', List], ['grid', LayoutGrid]] as const
const SORTS = [['name', ArrowDownAZ], ['type', Shapes], ['size', Scale], ['modified', CalendarClock]] as const

export default function FileToolbar({
  viewMode, onViewModeChange, sortKey, onSort, onNewFile, onNewFolder, onUpload, onRefresh, loading,
  clipboard, onPaste, searchQuery, onSearchQueryChange, onSearchSubmit, canWrite, t,
}: Props) {
  const filesRef = useRef<HTMLInputElement>(null)
  const folderRef = useRef<HTMLInputElement>(null)
  const picked = (event: React.ChangeEvent<HTMLInputElement>) => {
    // EN: Copy the list first. It belongs to the input, and clearing the input empties it.
    // JA: 先に一覧をコピーする。一覧は入力欄のもので、入力欄を空にすると一緒に空になる。
    const files = Array.from(event.target.files ?? [])
    event.target.value = ''
    if (files.length > 0) onUpload({ kind: 'picker', files })
  }
  const pickFolder = async () => {
    // EN: This picker shows progress from the start, but only exists on HTTPS and localhost.
    // JA: この選択画面なら最初から進み具合を示せるが、HTTPS と localhost でしか使えない。
    if ('showDirectoryPicker' in window) {
      try {
        const handle: DirectoryHandle = await (window as any).showDirectoryPicker({ mode: 'read' })
        onUpload({ kind: 'handle', handle })
      } catch {
        // EN: The user closed the picker. JA: 利用者が選択画面を閉じた。
      }
    } else if ('webkitdirectory' in HTMLInputElement.prototype) folderRef.current?.click()
    else toast.error(t('import.folder_selection_unsupported'))
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2.5">
        <form role="search" onSubmit={(event) => { event.preventDefault(); onSearchSubmit(searchQuery) }} className="relative min-w-0 flex-1 basis-56">
          <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => {
              onSearchQueryChange(event.target.value)
              if (!event.target.value) onSearchSubmit('')
            }}
            aria-label={t('files.search_placeholder')}
            placeholder={t('files.search_placeholder')}
            className={cn(INPUT_CLASS, 'pl-10')}
          />
        </form>
        {canWrite && (
          <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:gap-2.5">
            <button type="button" onClick={() => filesRef.current?.click()} className="btn-puffy inline-flex min-h-11 items-center justify-center gap-2 whitespace-nowrap px-3 text-sm sm:px-4">
              <Upload size={17} aria-hidden="true" /> {t('files.upload')}
            </button>
            <button type="button" onClick={() => { void pickFolder() }} className="btn-plain inline-flex min-h-11 items-center justify-center gap-2 whitespace-nowrap px-3 text-sm sm:px-4">
              <FolderUp size={17} aria-hidden="true" /> {t('files.upload_folder')}
            </button>
          </div>
        )}
        <div className="ml-auto flex items-center gap-2 sm:gap-2.5">
          {canWrite && (
            <ActionMenu
              label={t('files.new_menu')}
              showLabel
              items={[
                { key: 'file', label: t('files.new_file'), icon: FilePlus, onSelect: onNewFile },
                { key: 'folder', label: t('files.new_folder'), icon: FolderPlus, onSelect: onNewFolder },
              ]}
            />
          )}
          <ActionMenu
            label={t('files.view_menu')}
            items={[
              ...VIEWS.map(([mode, icon]) => ({ key: `view_${mode}`, label: t(`files.view_${mode}`), icon, checked: viewMode === mode, onSelect: () => onViewModeChange(mode) })),
              ...SORTS.map(([key, icon]) => ({ key: `sort_${key}`, label: t(`files.sort_by_${key}`), icon, checked: sortKey === key, onSelect: () => onSort(key) })),
              { key: 'refresh', label: t('common.refresh'), icon: RefreshCw, onSelect: onRefresh, disabled: loading },
            ]}
          />
          <input ref={filesRef} type="file" multiple className="hidden" aria-hidden="true" tabIndex={-1} onChange={picked} />
          {/* @ts-expect-error EN: Browser extension missing from the React types. JA: React の型にない、ブラウザ独自の属性。 */}
          <input ref={folderRef} type="file" webkitdirectory="true" directory="" multiple className="hidden" aria-hidden="true" tabIndex={-1} onChange={picked} />
        </div>
      </div>

      {clipboard && canWrite && (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-pastel-yellow/45 px-4 py-2.5 dark:bg-dream-neon-yellow/10">
          <p className="min-w-0 flex-1 text-sm font-bold text-gray-800 dark:text-white">{t('files.paste_ready', { count: clipboard.paths.length })}</p>
          <button type="button" onClick={onPaste} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"><ClipboardPaste size={17} aria-hidden="true" /> {t('files.paste_here')}</button>
        </div>
      )}
    </div>
  )
}

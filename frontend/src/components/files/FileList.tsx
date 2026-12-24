'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Files and folders of the current directory. Files dropped here are uploaded into it.
 * JA: 表示中のフォルダの中身。ここにファイルを落とすと、そのフォルダへ送る。
 */
import { useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowDown, ArrowUp, UploadCloud } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'
import type { SortDirection, SortKey, ViewMode } from '@/hooks/useFileManager'
import { cn } from '@/lib/utils'
import type { FileItem } from '@/types'
import FileRow from './FileRow'

interface Props {
  items: FileItem[]
  loading: boolean
  emptyText: string
  viewMode: ViewMode
  sortKey: SortKey
  sortDirection: SortDirection
  onSort: (key: SortKey) => void
  selectedPaths: Set<string>
  onToggleSelect: (path: string, index: number, isShift: boolean, isCtrl: boolean) => void
  onSelectAll: () => void
  onClearSelection: () => void
  menuItemsFor: (item: FileItem) => ActionMenuItem[]
  onContextMenu: (x: number, y: number, item: FileItem) => void
  onOpen: (item: FileItem) => void
  /** EN: Omitted when the user may not write. JA: 書き込みの権限がない場合は渡さない。 */
  onDrop?: (files: FileList) => void
  formatDate: (ts: number) => string
  t: (key: string, params?: Record<string, string | number>) => string
}

const LAYOUTS: Record<ViewMode, string> = {
  table: 'space-y-0.5',
  list: 'grid gap-1 md:grid-cols-2 xl:grid-cols-3',
  grid: 'grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6',
}

const COLUMNS: { key: SortKey; label: string; className: string }[] = [
  { key: 'name', label: 'files.sort_name', className: 'min-w-0 flex-1' },
  { key: 'type', label: 'files.sort_type', className: 'w-20 shrink-0' },
  { key: 'size', label: 'files.sort_size', className: 'w-24 shrink-0 justify-end' },
  { key: 'modified', label: 'files.sort_date', className: 'w-44 shrink-0 justify-end' },
]

export default function FileList({
  items, loading, emptyText, viewMode, sortKey, sortDirection, onSort, selectedPaths, onToggleSelect, onSelectAll, onClearSelection,
  menuItemsFor, onContextMenu, onOpen, onDrop, formatDate, t,
}: Props) {
  const [dragging, setDragging] = useState(false)
  const depthRef = useRef(0)
  const SortArrow = sortDirection === 'asc' ? ArrowUp : ArrowDown
  const allSelected = items.length > 0 && selectedPaths.size === items.length

  const dropHandlers = onDrop && {
    onDragEnter: (event: React.DragEvent) => {
      event.preventDefault()
      depthRef.current += 1
      if (event.dataTransfer.items?.length) setDragging(true)
    },
    onDragLeave: (event: React.DragEvent) => {
      event.preventDefault()
      depthRef.current -= 1
      if (depthRef.current === 0) setDragging(false)
    },
    onDragOver: (event: React.DragEvent) => event.preventDefault(),
    onDrop: (event: React.DragEvent) => {
      event.preventDefault()
      depthRef.current = 0
      setDragging(false)
      if (event.dataTransfer.files?.length) onDrop(event.dataTransfer.files)
    },
  }

  return (
    <div {...dropHandlers} className="card-puffy relative min-h-80 p-2 sm:p-4">
      <AnimatePresence>
        {dragging && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="pointer-events-none absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 rounded-3xl border-4 border-dashed border-pastel-blue bg-white/85 dark:bg-dream-surface/90"
          >
            <UploadCloud size={56} aria-hidden="true" className="text-blue-600 dark:text-dream-neon-blue" />
            <p className="text-xl font-black text-gray-800 dark:text-white">{t('files.drop_here')}</p>
          </motion.div>
        )}
      </AnimatePresence>

      {items.length === 0 ? (
        loading
          ? <LoadingSpinner className="py-20" />
          : <p className="py-20 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{emptyText}</p>
      ) : (
        <>
          <div className="mb-1 flex items-center gap-1 border-b border-pastel-blue/30 pr-1 dark:border-dream-border sm:gap-2">
            <label className="flex h-11 w-9 shrink-0 cursor-pointer items-center justify-center">
              <input type="checkbox" checked={allSelected} onChange={(event) => { if (event.target.checked) onSelectAll(); else onClearSelection() }} aria-label={t('files.select_all')} className="h-5 w-5 cursor-pointer accent-pink-500" />
            </label>
            <span className={cn('text-sm font-bold text-gray-600 dark:text-gray-300', viewMode === 'table' && 'lg:hidden')}>{t('files.select_all')}</span>
            {viewMode === 'table' && (
              <div className="hidden min-w-0 flex-1 items-center gap-3 pr-13 lg:flex">
                {COLUMNS.map(({ key, label, className }) => (
                  <button key={key} type="button" onClick={() => onSort(key)} className={cn('inline-flex min-h-11 items-center gap-1 text-sm font-bold text-gray-600 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white', className)}>
                    {t(label)} {sortKey === key && <SortArrow size={15} aria-hidden="true" />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <ul className={cn(LAYOUTS[viewMode], loading && 'opacity-60')}>
            {items.map((item, index) => (
              <FileRow
                key={item.path}
                item={item}
                viewMode={viewMode}
                isSelected={selectedPaths.has(item.path)}
                menuItems={menuItemsFor(item)}
                onToggleSelect={(shift, ctrl) => onToggleSelect(item.path, index, shift, ctrl)}
                onContextMenu={(x, y) => onContextMenu(x, y, item)}
                onOpen={() => onOpen(item)}
                formatDate={formatDate}
                t={t}
              />
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

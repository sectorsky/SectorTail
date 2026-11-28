'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Interactive file list supporting table, grid, and list views with multi-item selection.
 * JA: テーブル、グリッド、リスト表示および複数選択に対応したファイル一覧コンポーネント。
 */
import { useState, useRef } from 'react'
import { FileItem } from '@/types'
import { ViewMode, SortKey, SortDirection } from '@/hooks/useFileManager'
import FileRow from './FileRow'
import { Folder, UploadCloud, ArrowDown, ArrowUp } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

interface Props {
  items: FileItem[]
  viewMode: ViewMode
  sortKey: SortKey
  sortDirection: SortDirection
  onSort: (key: SortKey) => void
  selectedPaths: Set<string>
  onToggleSelect: (path: string, index: number, isShift: boolean, isCtrl: boolean) => void
  onSelectAll: () => void
  onClearSelection: () => void
  onContextMenu: (x: number, y: number, item: FileItem) => void
  onItemClick: (item: FileItem) => void
  onDrop: (files: FileList) => void
  formatDate: (ts: number) => string
  t: (key: string) => string
}

/**
 * EN: Renders ascending or descending sort direction icon for the active column header.
 * JA: アクティブなソート列ヘッダーに対して昇順・降順アイコンを描画する。
 */
function SortIcon({
  column,
  sortKey,
  sortDirection,
}: {
  column: SortKey
  sortKey: SortKey
  sortDirection: SortDirection
}) {
  if (sortKey !== column) return null
  return sortDirection === 'asc' ? <ArrowUp size={12} /> : <ArrowDown size={12} />
}

export default function FileList({
  items, viewMode, sortKey, sortDirection, onSort,
  selectedPaths, onToggleSelect, onSelectAll, onClearSelection, onContextMenu, onItemClick, onDrop, formatDate, t
}: Props) {
  const [isDragging, setIsDragging] = useState(false)
  const dragCounter = useRef(0)

  const handleDragEnter = (e: React.DragEvent) => {
    e.preventDefault()
    dragCounter.current += 1
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setIsDragging(true)
    }
  }

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault()
    dragCounter.current -= 1
    if (dragCounter.current === 0) {
      setIsDragging(false)
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    dragCounter.current = 0
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      onDrop(e.dataTransfer.files)
    }
  }

  return (
    <div
      className="relative min-h-[400px] card-puffy p-2 sm:p-4"
      onDragEnter={handleDragEnter}
      onDragLeave={handleDragLeave}
      onDragOver={handleDragOver}
      onDrop={handleDrop}
    >
      <AnimatePresence>
        {isDragging && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 z-30 bg-pastel-blue/20 backdrop-blur-sm rounded-3xl border-4 border-dashed border-pastel-blue flex flex-col items-center justify-center"
          >
            <UploadCloud size={64} className="text-blue-500 mb-4 animate-bounce" />
            <p className="text-2xl font-black text-blue-600">{t('files.drop_here')}</p>
          </motion.div>
        )}
      </AnimatePresence>

      {viewMode === 'table' && items.length > 0 && (
        <div className="mb-2 flex items-center gap-3 border-b border-pastel-blue/20 px-3 py-2 dark:border-dream-border sm:px-4">
          <div className="w-9 flex items-center justify-center">
            <input
              type="checkbox"
              checked={items.length > 0 && selectedPaths.size === items.length}
              onChange={(e) => {
                if (e.target.checked) onSelectAll()
                else onClearSelection()
              }}
              aria-label={t('files.select_all')}
              className="h-4 w-4 rounded cursor-pointer"
            />
          </div>
          <div className="w-5" />
          <div className="flex flex-1 min-w-0 items-center gap-1 sm:gap-4">
            <button onClick={() => onSort('name')} className="flex flex-1 min-w-0 items-center gap-1 text-xs font-bold text-gray-400 hover:text-gray-600 dark:hover:text-gray-200">
              {t('files.sort_name')} <SortIcon column="name" sortKey={sortKey} sortDirection={sortDirection} />
            </button>
            <button onClick={() => onSort('type')} className="hidden w-20 shrink-0 items-center gap-1 text-xs font-bold text-gray-400 hover:text-gray-600 md:flex dark:hover:text-gray-200">
              {t('files.sort_type')} <SortIcon column="type" sortKey={sortKey} sortDirection={sortDirection} />
            </button>
            <button onClick={() => onSort('size')} className="hidden w-24 shrink-0 items-center justify-end gap-1 text-xs font-bold text-gray-400 hover:text-gray-600 sm:flex dark:hover:text-gray-200">
              <SortIcon column="size" sortKey={sortKey} sortDirection={sortDirection} /> {t('files.sort_size')}
            </button>
            <button onClick={() => onSort('modified')} className="hidden w-44 shrink-0 items-center justify-end gap-1 text-xs font-bold text-gray-400 hover:text-gray-600 lg:flex dark:hover:text-gray-200">
              <SortIcon column="modified" sortKey={sortKey} sortDirection={sortDirection} /> {t('files.sort_date')}
            </button>
          </div>
        </div>
      )}

      {items.length === 0 ? (
        <div className="flex flex-col items-center justify-center h-64 text-gray-400">
          <Folder size={48} className="mb-4 opacity-30" />
          <p className="font-bold">{t('files.empty_dir')}</p>
        </div>
      ) : (
        <div
          className={
            viewMode === 'grid'
              ? 'grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6'
              : viewMode === 'list'
                ? 'grid grid-cols-1 gap-1.5 md:grid-cols-2 xl:grid-cols-3'
                : 'divide-y divide-pastel-blue/10 dark:divide-dream-border/40'
          }
        >
          {items.map((item, index) => (
            <FileRow
              key={item.path}
              item={item}
              viewMode={viewMode}
              isSelected={selectedPaths.has(item.path)}
              onToggleSelect={(shift, ctrl) => onToggleSelect(item.path, index, shift, ctrl)}
              onContextMenu={(x, y) => onContextMenu(x, y, item)}
              onClick={() => onItemClick(item)}
              formatDate={formatDate}
            />
          ))}
        </div>
      )}
    </div>
  )
}

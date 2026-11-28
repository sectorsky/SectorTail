'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Single file or directory row entry rendering metadata, selection checkboxes, and click handlers.
 * JA: メタデータ、選択チェックボックス、およびクリック操作を描画する単一ファイル/ディレクトリエントリ。
 */
import { useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { FileItem } from '@/types'
import { Folder, FileText, Check } from 'lucide-react'
import { formatBytes } from '@/lib/utils'

/**
 * EN: Props for FileRow component.
 * JA: FileRow コンポーネントのプロパティ定義。
 */
interface Props {
  item: FileItem
  viewMode: 'table' | 'grid' | 'list'
  isSelected: boolean
  onToggleSelect: (isShift: boolean, isCtrl: boolean) => void
  onContextMenu: (x: number, y: number) => void
  onClick: () => void
  formatDate: (ts: number) => string
}

const EDITABLE_EXTS = new Set(['txt','json','yml','yaml','properties','cfg','conf','xml','toml','ini','md','sh','bat','log','py','js','ts'])
function isEditable(name: string) { return EDITABLE_EXTS.has(name.split('.').pop()?.toLowerCase() || '') }

export default function FileRow({
  item, viewMode, isSelected, onToggleSelect, onContextMenu, onClick, formatDate
}: Props) {
  const longPressTimer = useRef<NodeJS.Timeout | null>(null)
  const [isLongPressing, setIsLongPressing] = useState(false)

  const handleContextMenu = (e: React.MouseEvent) => {
    e.preventDefault()
    onContextMenu(e.clientX, e.clientY)
  }

  const handleTouchStart = (e: React.TouchEvent) => {
    const touch = e.touches[0]
    longPressTimer.current = setTimeout(() => {
      setIsLongPressing(true)
      onContextMenu(touch.clientX, touch.clientY)
    }, 500)
  }

  const handleTouchEnd = () => {
    if (longPressTimer.current) clearTimeout(longPressTimer.current)
    if (isLongPressing) {
      setIsLongPressing(false)
    }
  }

  const handleTouchMove = () => {
    if (longPressTimer.current) clearTimeout(longPressTimer.current)
    setIsLongPressing(false)
  }

  const handleCheckboxClick = (e: React.MouseEvent) => {
    e.stopPropagation()
    onToggleSelect(e.shiftKey, e.ctrlKey || e.metaKey)
  }

  const Icon = item.is_dir ? Folder : FileText
  const iconColor = item.is_dir ? 'text-yellow-400' : isEditable(item.name) ? 'text-blue-400' : 'text-gray-400'
  const ext = item.is_dir ? '' : item.name.split('.').pop()?.toUpperCase() || 'FILE'

  if (viewMode === 'grid') {
    return (
      <motion.div
        whileHover={{ y: -2, scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        onContextMenu={handleContextMenu}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        onTouchMove={handleTouchMove}
        onClick={onClick}
        className={`relative flex flex-col items-center justify-center p-4 rounded-3xl border-2 transition-all cursor-pointer ${
          isSelected
            ? 'bg-pastel-pink/10 border-pastel-pink shadow-puffy-pink'
            : 'bg-white dark:bg-dream-surface border-transparent hover:border-pastel-blue/30 shadow-sm'
        }`}
      >
        <div className="absolute top-3 left-3" onClick={handleCheckboxClick}>
          <div className={`w-5 h-5 rounded-md border-2 flex items-center justify-center transition-colors ${
            isSelected ? 'bg-pastel-pink border-pastel-pink text-white' : 'border-gray-300 dark:border-gray-600'
          }`}>
            {isSelected && <Check size={12} strokeWidth={4} />}
          </div>
        </div>
        <Icon size={48} className={`mb-3 ${iconColor}`} />
        <p className="text-sm font-bold text-gray-700 dark:text-white text-center w-full truncate px-2">{item.name}</p>
        <p className="text-xs text-gray-400 mt-1">{item.is_dir ? 'Folder' : formatBytes(item.size)}</p>
      </motion.div>
    )
  }

  return (
    <motion.div
      whileHover={{ x: 2 }}
      onContextMenu={handleContextMenu}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      onTouchMove={handleTouchMove}
      onClick={onClick}
      className={`group flex cursor-pointer items-center gap-3 rounded-2xl px-3 py-2.5 transition-all sm:px-4 ${
        isSelected
          ? 'bg-pastel-pink/10 border border-pastel-pink/30'
          : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-bg border border-transparent'
      }`}
    >
      <div className="flex-shrink-0 p-2" onClick={handleCheckboxClick}>
        <div className={`w-5 h-5 rounded-md border-2 flex items-center justify-center transition-colors ${
          isSelected ? 'bg-pastel-pink border-pastel-pink text-white' : 'border-gray-300 dark:border-gray-600 group-hover:border-pastel-blue'
        }`}>
          {isSelected && <Check size={12} strokeWidth={4} />}
        </div>
      </div>

      <Icon size={20} className={`flex-shrink-0 ${iconColor}`} />

      <div className="flex-1 min-w-0 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-4">
        <span className="font-bold text-sm text-gray-800 dark:text-white truncate flex-1">{item.name}</span>
        
        {viewMode === 'table' && (
          <>
            <span className="hidden w-20 shrink-0 font-mono text-xs text-gray-400 md:block">{ext}</span>
            <span className="hidden w-24 shrink-0 text-right text-xs text-gray-400 sm:block">{item.is_dir ? '-' : formatBytes(item.size)}</span>
            <span className="hidden w-44 shrink-0 whitespace-nowrap text-right text-xs text-gray-400 lg:block">{formatDate(item.modified)}</span>
          </>
        )}
      </div>
    </motion.div>
  )
}

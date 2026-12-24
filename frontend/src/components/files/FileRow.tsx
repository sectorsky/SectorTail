'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One file or folder. Tapping the name opens it; the menu button holds what right-click and press-and-hold offer.
 * JA: ファイルまたはフォルダ 1 件。名前を押すと開き、右クリックや長押しと同じ操作をメニューボタンからも行える。
 */
import { useRef } from 'react'
import { FileArchive, FileText, Folder, type LucideIcon } from 'lucide-react'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import type { ViewMode } from '@/hooks/useFileManager'
import { isExtractableArchive } from '@/lib/archiveUtils'
import { fileExtension, isEditableFile } from '@/lib/fileTypes'
import { cn, formatBytes } from '@/lib/utils'
import type { FileItem } from '@/types'

const LONG_PRESS_MS = 500

interface Props {
  item: FileItem
  viewMode: ViewMode
  isSelected: boolean
  menuItems: ActionMenuItem[]
  onToggleSelect: (isShift: boolean, isCtrl: boolean) => void
  onContextMenu: (x: number, y: number) => void
  onOpen: () => void
  formatDate: (ts: number) => string
  t: (key: string, params?: Record<string, string | number>) => string
}

function iconOf(item: FileItem): [LucideIcon, string] {
  if (item.is_dir) return [Folder, 'text-amber-500']
  if (isExtractableArchive(item.name)) return [FileArchive, 'text-purple-600 dark:text-dream-neon-purple']
  return [FileText, isEditableFile(item.name) ? 'text-blue-600 dark:text-dream-neon-blue' : 'text-gray-500 dark:text-gray-300']
}

export default function FileRow({ item, viewMode, isSelected, menuItems, onToggleSelect, onContextMenu, onOpen, formatDate, t }: Props) {
  const timerRef = useRef<number | null>(null)
  const heldRef = useRef(false)
  const [Icon, iconColor] = iconOf(item)
  const size = item.is_dir ? '' : formatBytes(item.size)

  const cancelPress = () => {
    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    timerRef.current = null
  }
  const gestures = {
    onContextMenu: (event: React.MouseEvent) => {
      event.preventDefault()
      onContextMenu(event.clientX, event.clientY)
    },
    onTouchStart: (event: React.TouchEvent) => {
      const { clientX, clientY } = event.touches[0]
      heldRef.current = false
      timerRef.current = window.setTimeout(() => {
        heldRef.current = true
        onContextMenu(clientX, clientY)
      }, LONG_PRESS_MS)
    },
    onTouchEnd: cancelPress,
    onTouchMove: cancelPress,
  }
  // EN: Lifting the finger after press-and-hold also fires a click, which must not open the file.
  // JA: 長押しのあとに指を離すとクリックも発生するため、そのときはファイルを開かない。
  const open = () => {
    if (heldRef.current) heldRef.current = false
    else onOpen()
  }

  const checkbox = (
    <label className="flex h-11 w-9 shrink-0 cursor-pointer items-center justify-center">
      <input
        type="checkbox"
        checked={isSelected}
        aria-label={t('files.select_item', { name: item.name })}
        onChange={() => undefined}
        onClick={(event) => onToggleSelect(event.shiftKey, event.ctrlKey || event.metaKey)}
        className="h-5 w-5 cursor-pointer accent-pink-500"
      />
    </label>
  )
  const menu = <ActionMenu label={t('files.item_menu', { name: item.name })} items={menuItems} className="shrink-0 border-transparent bg-transparent shadow-none" />
  const tone = isSelected ? 'bg-pastel-pink/25 dark:bg-dream-neon-pink/15' : 'hover:bg-pastel-blue/15 dark:hover:bg-dream-bg/60'

  if (viewMode === 'grid') {
    return (
      <li {...gestures} className={cn('flex flex-col rounded-3xl p-2', isSelected ? tone : 'bg-pastel-blue/10 hover:bg-pastel-blue/20 dark:bg-dream-bg/50 dark:hover:bg-dream-bg/80')}>
        <div className="flex items-center justify-between">{checkbox}{menu}</div>
        <button type="button" onClick={open} className="flex flex-1 flex-col items-center gap-2 px-2 pb-3 text-center">
          <Icon size={42} aria-hidden="true" className={iconColor} />
          <span className="line-clamp-2 w-full break-all text-sm font-bold text-gray-800 dark:text-white">{item.name}</span>
          <span className="text-xs text-gray-600 dark:text-gray-300">{size || t('files.folder')}</span>
        </button>
      </li>
    )
  }

  return (
    <li {...gestures} className={cn('flex items-center gap-1 rounded-2xl pr-1 sm:gap-2', tone)}>
      {checkbox}
      <button type="button" onClick={open} className="flex min-h-12 min-w-0 flex-1 items-center gap-3 py-1.5 text-left">
        <Icon size={20} aria-hidden="true" className={cn('shrink-0', iconColor)} />
        <span className="min-w-0 flex-1">
          <span className="block break-all text-sm font-bold text-gray-800 dark:text-white">{item.name}</span>
          <span className={cn('block text-xs text-gray-600 dark:text-gray-300', viewMode === 'table' && 'lg:hidden')}>{[size, formatDate(item.modified)].filter(Boolean).join(t('ui.list_separator'))}</span>
        </span>
        {viewMode === 'table' && (
          <>
            <span className="hidden w-20 shrink-0 font-mono text-xs text-gray-600 dark:text-gray-300 lg:block">{item.is_dir ? '' : fileExtension(item.name).toUpperCase()}</span>
            <span className="hidden w-24 shrink-0 text-right text-sm tabular-nums text-gray-600 dark:text-gray-300 lg:block">{size || '-'}</span>
            <span className="hidden w-44 shrink-0 text-right text-sm tabular-nums text-gray-600 dark:text-gray-300 lg:block">{formatDate(item.modified)}</span>
          </>
        )}
      </button>
      {menu}
    </li>
  )
}

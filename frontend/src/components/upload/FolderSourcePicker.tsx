'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Asks for the folder to send. It uses the picker that shows progress from the start where the browser has it, and
 *     otherwise recommends dragging, because the older picker shows nothing until every file has been counted.
 * JA: 送るフォルダを尋ねる。ブラウザが対応していれば、最初から進み具合を示せる選択画面を使う。対応していない場合は
 *     ドラッグを勧める。従来の選択画面は、全ファイルを数え終わるまで何も表示できないため。
 */
import { useSyncExternalStore, useState, type DragEvent } from 'react'
import { FolderUp } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { readDroppedEntries, type DirectoryHandle, type UploadSource } from '@/lib/upload/sourceFiles'
import { cn } from '@/lib/utils'

const noChanges = () => () => undefined
const supports = (check: () => boolean) => ({ now: check, server: () => false })
const directoryPicker = supports(() => 'showDirectoryPicker' in window)
const folderInput = supports(() => 'webkitdirectory' in HTMLInputElement.prototype)
const finePointer = supports(() => window.matchMedia?.('(pointer: fine)').matches ?? false)

export default function FolderSourcePicker({ onSelect }: { onSelect: (source: UploadSource) => void }) {
  const { t } = useI18n()
  const hasDirectoryPicker = useSyncExternalStore(noChanges, directoryPicker.now, directoryPicker.server)
  const hasFolderInput = useSyncExternalStore(noChanges, folderInput.now, folderInput.server)
  const canDrag = useSyncExternalStore(noChanges, finePointer.now, finePointer.server)
  const [dragOver, setDragOver] = useState(false)

  const drop = (event: DragEvent) => {
    event.preventDefault()
    setDragOver(false)
    const entries = readDroppedEntries(event.dataTransfer)
    if (entries.length > 0) onSelect({ kind: 'drop', entries })
  }

  const openPicker = async () => {
    try {
      const handle: DirectoryHandle = await (window as any).showDirectoryPicker({ mode: 'read' })
      onSelect({ kind: 'handle', handle })
    } catch {
      // EN: The user closed the picker. JA: 利用者が選択画面を閉じた。
    }
  }

  const buttonClass = 'btn-puffy inline-flex min-h-12 cursor-pointer items-center gap-2 px-5 text-sm'
  return (
    <div
      onDragOver={(event) => { event.preventDefault(); setDragOver(true) }}
      onDragLeave={() => setDragOver(false)}
      onDrop={drop}
      className={cn('space-y-3 rounded-3xl border-2 border-dashed p-6 text-center transition-colors', dragOver ? 'border-pastel-blue bg-pastel-blue/20' : 'border-line')}
    >
      {canDrag && <p className="text-base font-bold text-gray-700 dark:text-gray-100">{t('import.drop_folder')}</p>}
      {hasDirectoryPicker ? (
        <button type="button" onClick={() => { void openPicker() }} className={buttonClass}>
          <FolderUp size={16} aria-hidden="true" /> {t('import.pick_folder')}
        </button>
      ) : hasFolderInput ? (
        <>
          <label className={cn(buttonClass, 'focus-within:ring-2 focus-within:ring-pastel-blue')}>
            <FolderUp size={16} aria-hidden="true" /> {t('import.pick_folder')}
            <input
              type="file"
              className="sr-only"
              multiple
              // @ts-expect-error webkitdirectory is a non-standard directory upload attribute
              webkitdirectory=""
              onChange={(event) => { if (event.target.files?.length) onSelect({ kind: 'picker', files: Array.from(event.target.files) }) }}
            />
          </label>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t(canDrag ? 'import.picker_slow_drag' : 'import.picker_slow')}</p>
        </>
      ) : (
        <p className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('import.folder_selection_unsupported')}</p>
      )}
    </div>
  )
}

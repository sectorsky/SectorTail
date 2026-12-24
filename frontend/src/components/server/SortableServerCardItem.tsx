'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Drag-and-drop frame with buttons for the reorder mode of the server list.
 * JA: サーバー一覧の並べ替えモードで使う、ドラッグと移動ボタンの枠。
 */

import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight, GripVertical, Lock } from 'lucide-react'
import { ServerOrderItemState } from '@/hooks/useServerOrder'
import { useI18n } from '@/contexts/I18nContext'

interface SortableServerCardItemProps {
  /** EN: Key of the server or server group being moved. JA: 動かすサーバーまたはサーバーグループのキー。 */
  itemKey: string
  index: number
  itemState: ServerOrderItemState
  isDragging: boolean
  isDragOver: boolean
  disabled: boolean
  onMovePrev: (key: string) => void
  onMoveNext: (key: string) => void
  onDragStart: (key: string) => void
  onDragOver: (key: string) => void
  onDrop: (key: string) => void
  onDragEnd: () => void
  children: ReactNode
}

export default function SortableServerCardItem({
  itemKey, index, itemState, isDragging, isDragOver, disabled, onMovePrev, onMoveNext, onDragStart, onDragOver, onDrop, onDragEnd, children,
}: SortableServerCardItemProps) {
  const { t } = useI18n()
  const { canEdit, canMovePrev, canMoveNext } = itemState
  const interactive = canEdit && !disabled

  const containerRingClass = !canEdit
    ? 'border-gray-200/80 dark:border-dream-border/60 bg-white/60 dark:bg-dream-surface opacity-75'
    : isDragOver
      ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/15 dark:bg-dream-neon-pink/15 ring-2 ring-pastel-pink/70 dark:ring-dream-neon-pink/60'
      : isDragging
        ? 'border-pastel-blue dark:border-dream-neon-blue bg-panel opacity-60 scale-[0.98]'
        : 'border-pastel-blue/50 dark:border-dream-neon-blue/40 bg-panel'

  return (
    <div
      draggable={interactive}
      onDragStart={(e) => {
        if (!interactive) return
        e.dataTransfer.effectAllowed = 'move'
        e.dataTransfer.setData('text/plain', itemKey)
        onDragStart(itemKey)
      }}
      onDragOver={(e) => {
        if (!interactive) return
        e.preventDefault()
        e.dataTransfer.dropEffect = 'move'
        onDragOver(itemKey)
      }}
      onDrop={(e) => {
        if (!interactive) return
        e.preventDefault()
        onDrop(itemKey)
      }}
      onDragEnd={onDragEnd}
      className={`flex h-full flex-col space-y-2 rounded-3xl border-2 p-2.5 shadow-sm transition-all ${containerRingClass}`}
    >
      <div className="flex items-center justify-between gap-2 px-1.5 pt-0.5">
        <div className="flex min-w-0 items-center gap-2">
          {canEdit ? (
            <span
              className="inline-flex cursor-grab items-center gap-1.5 text-xs font-extrabold text-gray-600 active:cursor-grabbing dark:text-gray-200"
              aria-hidden="true"
            >
              <GripVertical size={16} className="shrink-0 text-gray-400 dark:text-dream-neon-blue" />
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-400">
              <Lock size={13} className="shrink-0" />
              <span className="truncate">{t('servers.reorder_locked')}</span>
            </span>
          )}
          <span className="rounded-full border border-line bg-white/90 px-2.5 py-0.5 text-xs font-extrabold text-gray-700 shadow-xs dark:bg-well dark:text-gray-200">
            #{index + 1}
          </span>
        </div>

        {canEdit && (
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => onMovePrev(itemKey)}
              disabled={disabled || !canMovePrev}
              aria-label={t('servers.reorder_move_prev')}
              title={t('servers.reorder_move_prev')}
              className="rounded-xl border border-line bg-white p-1.5 text-gray-600 shadow-xs transition-colors hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-35 dark:bg-well dark:text-gray-200 dark:hover:bg-dream-surface"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              onClick={() => onMoveNext(itemKey)}
              disabled={disabled || !canMoveNext}
              aria-label={t('servers.reorder_move_next')}
              title={t('servers.reorder_move_next')}
              className="rounded-xl border border-line bg-white p-1.5 text-gray-600 shadow-xs transition-colors hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-35 dark:bg-well dark:text-gray-200 dark:hover:bg-dream-surface"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>

      {/* EN: Suppress link navigation and card actions so dragging/clicking never triggers accidental server mutations.
          JA: 並べ替え操作中の誤遷移やサーバー操作実行を防ぐため、配下カードのポインター操作を無効化する。 */}
      <div className="pointer-events-none flex-1 select-none">
        {children}
      </div>
    </div>
  )
}

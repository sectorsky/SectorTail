'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Wrapper component rendering either an interactive ServerCard or a draggable/step-movable reorder wrapper.
 * JA: 通常表示時は ServerCard を描画し、並べ替えモード時はドラッグ＆ボタン操作用ハンドル付きのラッパーを描画するコンポーネント。
 */

import { ChevronLeft, ChevronRight, GripVertical, Lock } from 'lucide-react'
import ServerCard from '@/components/server/ServerCard'
import type { BgTask } from '@/hooks/useTaskPoller'
import { ServerOrderItemState } from '@/hooks/useServerOrder'
import { useI18n } from '@/contexts/I18nContext'
import { MinecraftServer } from '@/types'

interface SortableServerCardItemProps {
  server: MinecraftServer
  index: number
  tasks?: BgTask[]
  isReordering: boolean
  itemState: ServerOrderItemState
  isDragging: boolean
  isDragOver: boolean
  disabled: boolean
  selected?: boolean
  onToggleSelect?: (serverId: string) => void
  onTagClick?: (tag: string) => void
  onClone?: () => void
  onRefresh: () => void
  onDelete: () => void
  onMovePrev: (serverId: string) => void
  onMoveNext: (serverId: string) => void
  onDragStart: (serverId: string) => void
  onDragOver: (serverId: string) => void
  onDrop: (serverId: string) => void
  onDragEnd: () => void
}

/**
 * EN: Wrap ServerCard with accessible drag-and-drop and directional reorder controls during reorder mode.
 * JA: 並べ替えモード中にドラッグ＆ドロップと前後移動ボタンを提供するラッパーコンポーネント。
 */
export default function SortableServerCardItem({
  server,
  index,
  tasks,
  isReordering,
  itemState,
  isDragging,
  isDragOver,
  disabled,
  selected,
  onToggleSelect,
  onTagClick,
  onClone,
  onRefresh,
  onDelete,
  onMovePrev,
  onMoveNext,
  onDragStart,
  onDragOver,
  onDrop,
  onDragEnd,
}: SortableServerCardItemProps) {
  const { t } = useI18n()

  if (!isReordering) {
    return (
      <ServerCard
        server={server}
        tasks={tasks}
        selected={selected}
        onToggleSelect={onToggleSelect ? () => onToggleSelect(server.id) : undefined}
        onTagClick={onTagClick}
        onClone={onClone}
        onRefresh={onRefresh}
        onDelete={onDelete}
      />
    )
  }

  const { canEdit, canMovePrev, canMoveNext } = itemState
  const interactive = canEdit && !disabled

  const containerRingClass = !canEdit
    ? 'border-gray-200/80 dark:border-dream-border/60 bg-white/60 dark:bg-dream-surface/40 opacity-75'
    : isDragOver
      ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/15 dark:bg-dream-neon-pink/15 ring-2 ring-pastel-pink/70 dark:ring-dream-neon-pink/60'
      : isDragging
        ? 'border-pastel-blue dark:border-dream-neon-blue bg-pastel-blue/20 dark:bg-dream-surface/80 opacity-60 scale-[0.98]'
        : 'border-pastel-blue/50 dark:border-dream-neon-blue/40 bg-pastel-blue/15 dark:bg-dream-surface/70'

  return (
    <div
      draggable={interactive}
      onDragStart={(e) => {
        if (!interactive) return
        e.dataTransfer.effectAllowed = 'move'
        e.dataTransfer.setData('text/plain', server.id)
        onDragStart(server.id)
      }}
      onDragOver={(e) => {
        if (!interactive) return
        e.preventDefault()
        e.dataTransfer.dropEffect = 'move'
        onDragOver(server.id)
      }}
      onDrop={(e) => {
        if (!interactive) return
        e.preventDefault()
        onDrop(server.id)
      }}
      onDragEnd={onDragEnd}
      className={`flex h-full flex-col space-y-2 rounded-3xl border-2 p-2.5 shadow-sm transition-all ${containerRingClass}`}
    >
      <div className="flex items-center justify-between gap-2 px-1.5 pt-0.5">
        <div className="flex min-w-0 items-center gap-2">
          {canEdit ? (
            <span
              className="inline-flex cursor-grab items-center gap-1.5 text-xs font-black text-gray-600 active:cursor-grabbing dark:text-gray-200"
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
          <span className="rounded-full border border-pastel-blue/40 bg-white/90 px-2.5 py-0.5 text-xs font-black text-gray-700 shadow-xs dark:border-dream-border dark:bg-dream-bg/80 dark:text-gray-200">
            #{index + 1}
          </span>
        </div>

        {canEdit && (
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => onMovePrev(server.id)}
              disabled={disabled || !canMovePrev}
              aria-label={t('servers.reorder_move_prev')}
              title={t('servers.reorder_move_prev')}
              className="rounded-xl border border-pastel-blue/40 bg-white p-1.5 text-gray-600 shadow-xs transition-colors hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-35 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-surface"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              onClick={() => onMoveNext(server.id)}
              disabled={disabled || !canMoveNext}
              aria-label={t('servers.reorder_move_next')}
              title={t('servers.reorder_move_next')}
              className="rounded-xl border border-pastel-blue/40 bg-white p-1.5 text-gray-600 shadow-xs transition-colors hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-35 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-surface"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>

      {/* EN: Suppress link navigation and card actions so dragging/clicking never triggers accidental server mutations.
          JA: 並べ替え操作中の誤遷移やサーバー操作実行を防ぐため、配下カードのポインター操作を無効化する。 */}
      <div className="pointer-events-none flex-1 select-none">
        <ServerCard
          server={server}
          tasks={tasks}
          onRefresh={onRefresh}
          onDelete={onDelete}
        />
      </div>
    </div>
  )
}

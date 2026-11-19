'use client'

/**
 * EN: Wrapper component rendering either an interactive ServerCard or a draggable/step-movable reorder wrapper.
 * JA: 通常表示時は ServerCard を描画し、並べ替えモード時はドラッグ＆ボタン操作用ハンドル付きのラッパーを描画するコンポーネント。
 */

import { ChevronLeft, ChevronRight, GripVertical, Lock } from 'lucide-react'
import ServerCard from '@/components/server/ServerCard'
import { ServerOrderItemState } from '@/hooks/useServerOrder'
import { useI18n } from '@/contexts/I18nContext'
import { MinecraftServer } from '@/types'

interface SortableServerCardItemProps {
  server: MinecraftServer
  index: number
  isReordering: boolean
  itemState: ServerOrderItemState
  isDragging: boolean
  isDragOver: boolean
  disabled: boolean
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
  isReordering,
  itemState,
  isDragging,
  isDragOver,
  disabled,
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
      className={`rounded-3xl border-2 p-2.5 space-y-2 shadow-sm transition-all ${containerRingClass}`}
    >
      <div className="flex items-center justify-between gap-2 px-1.5 pt-0.5">
        <div className="flex items-center gap-2 min-w-0">
          {canEdit ? (
            <span
              className="inline-flex items-center gap-1.5 text-xs font-black text-gray-600 dark:text-gray-200 cursor-grab active:cursor-grabbing"
              aria-hidden="true"
            >
              <GripVertical size={16} className="text-gray-400 dark:text-dream-neon-blue shrink-0" />
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-400">
              <Lock size={13} className="shrink-0" />
              <span className="truncate">{t('servers.reorder_locked')}</span>
            </span>
          )}
          <span className="px-2.5 py-0.5 rounded-full text-xs font-black bg-white/90 dark:bg-dream-bg/80 text-gray-700 dark:text-gray-200 border border-pastel-blue/40 dark:border-dream-border shadow-xs">
            #{index + 1}
          </span>
        </div>

        {canEdit && (
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => onMovePrev(server.id)}
              disabled={disabled || !canMovePrev}
              aria-label={t('servers.reorder_move_prev')}
              title={t('servers.reorder_move_prev')}
              className="p-1.5 rounded-xl bg-white dark:bg-dream-bg border border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface shadow-xs transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              type="button"
              onClick={() => onMoveNext(server.id)}
              disabled={disabled || !canMoveNext}
              aria-label={t('servers.reorder_move_next')}
              title={t('servers.reorder_move_next')}
              className="p-1.5 rounded-xl bg-white dark:bg-dream-bg border border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface shadow-xs transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>

      {/* EN: Suppress link navigation and card actions so dragging/clicking never triggers accidental server mutations.
          JA: 並べ替え操作中の誤遷移やサーバー操作実行を防ぐため、配下カードのポインター操作を無効化する。 */}
      <div className="pointer-events-none select-none">
        <ServerCard
          server={server}
          onRefresh={onRefresh}
          onDelete={onDelete}
        />
      </div>
    </div>
  )
}

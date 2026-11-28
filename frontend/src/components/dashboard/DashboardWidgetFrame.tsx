'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Responsive wrapper frame around dashboard widgets providing drag-and-drop, move, resize, and hide controls in edit mode.
 * JA: ダッシュボード各ウィジェットのグリッド幅配置および編集モード時の並べ替え・幅切替・非表示操作を担うラッパーフレーム。
 */

import { ReactNode } from 'react'
import { ChevronLeft, ChevronRight, Columns2, EyeOff, GripVertical, RectangleHorizontal } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardLayoutItem, DashboardWidgetId } from '@/types'

interface DashboardWidgetFrameProps {
  item: DashboardLayoutItem
  index: number
  totalEnabled: number
  isEditing: boolean
  isDragging: boolean
  isDragOver: boolean
  disabled: boolean
  onMovePrev: (id: DashboardWidgetId) => void
  onMoveNext: (id: DashboardWidgetId) => void
  onToggleWidth: (id: DashboardWidgetId) => void
  onHide: (id: DashboardWidgetId) => void
  onDragStart: (id: DashboardWidgetId) => void
  onDragOver: (id: DashboardWidgetId) => void
  onDrop: (id: DashboardWidgetId) => void
  onDragEnd: () => void
  children: ReactNode
}

/**
 * EN: Wrap a widget component with responsive grid span and edit-mode customization chrome.
 * JA: レスポンシブ列幅制御および編集モード用コントロールバーでウィジェットを包むコンテナ。
 */
export default function DashboardWidgetFrame({
  item,
  index,
  totalEnabled,
  isEditing,
  isDragging,
  isDragOver,
  disabled,
  onMovePrev,
  onMoveNext,
  onToggleWidth,
  onHide,
  onDragStart,
  onDragOver,
  onDrop,
  onDragEnd,
  children,
}: DashboardWidgetFrameProps) {
  const { t } = useI18n()
  // EN: Apply min-w-0 so wide widget internals never force a half-width grid track past 50%.
  // JA: 内部要素の幅によって半幅グリッド列が 50% を超えて広がらないよう min-w-0 を付与する。
  const spanClass = item.width === 'full' ? 'min-w-0 md:col-span-2' : 'min-w-0 md:col-span-1'

  if (!isEditing) {
    return <div className={spanClass}>{children}</div>
  }

  const interactive = !disabled
  const ringClass = isDragOver
    ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/15 dark:bg-dream-neon-pink/15 ring-2 ring-pastel-pink/70 dark:ring-dream-neon-pink/60'
    : isDragging
      ? 'border-pastel-blue dark:border-dream-neon-blue bg-pastel-blue/20 dark:bg-dream-surface/80 opacity-60 scale-[0.98]'
      : 'border-pastel-blue/50 dark:border-dream-neon-blue/40 bg-pastel-blue/10 dark:bg-dream-surface/60'

  return (
    <div
      draggable={interactive}
      onDragStart={(e) => {
        if (!interactive) return
        e.dataTransfer.effectAllowed = 'move'
        e.dataTransfer.setData('text/plain', item.id)
        onDragStart(item.id)
      }}
      onDragOver={(e) => {
        if (!interactive) return
        e.preventDefault()
        e.dataTransfer.dropEffect = 'move'
        onDragOver(item.id)
      }}
      onDrop={(e) => {
        if (!interactive) return
        e.preventDefault()
        onDrop(item.id)
      }}
      onDragEnd={onDragEnd}
      className={`${spanClass} rounded-3xl border-2 p-2.5 space-y-2 shadow-sm transition-all ${ringClass}`}
    >
      <div className="flex items-center justify-between gap-2 px-1.5 flex-wrap">
        <div className="flex items-center gap-2 min-w-0">
          <GripVertical
            size={16}
            className="text-gray-400 dark:text-dream-neon-blue cursor-grab active:cursor-grabbing shrink-0"
          />
          <span className="px-2 py-0.5 rounded-full text-xs font-black bg-white/90 dark:bg-dream-bg/80 text-gray-700 dark:text-gray-200 border border-pastel-blue/40 dark:border-dream-border">
            #{index + 1}
          </span>
          <span className="text-xs font-extrabold text-gray-700 dark:text-gray-200 truncate">
            {t(`dashboard.widget_${item.id}`)}
          </span>
        </div>

        <div
          className="flex items-center gap-1.5 shrink-0"
          onDragStart={(e) => {
            e.preventDefault()
            e.stopPropagation()
          }}
        >
          <button
            type="button"
            disabled={disabled}
            aria-pressed={item.width === 'half'}
            onClick={() => onToggleWidth(item.id)}
            title={t('dashboard.toggle_width')}
            aria-label={t('dashboard.toggle_width')}
            className={`hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl border text-xs font-bold shadow-xs transition-colors whitespace-nowrap disabled:opacity-40 ${
              item.width === 'half'
                ? 'bg-pastel-purple/30 dark:bg-purple-900/40 border-pastel-purple/70 dark:border-dream-neon-purple/50 text-purple-800 dark:text-dream-neon-purple hover:bg-pastel-purple/45 dark:hover:bg-purple-900/55'
                : 'bg-white dark:bg-dream-bg border-pastel-blue/50 dark:border-dream-border text-gray-700 dark:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface'
            }`}
          >
            {item.width === 'full' ? <RectangleHorizontal size={14} /> : <Columns2 size={14} />}
            <span>{item.width === 'full' ? t('dashboard.width_full') : t('dashboard.width_half')}</span>
          </button>
          <button
            type="button"
            disabled={disabled || index <= 0}
            onClick={() => onMovePrev(item.id)}
            title={t('dashboard.move_prev')}
            aria-label={t('dashboard.move_prev')}
            className="p-1.5 rounded-xl bg-white dark:bg-dream-bg border border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface shadow-xs transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
          >
            <ChevronLeft size={15} />
          </button>
          <button
            type="button"
            disabled={disabled || index >= totalEnabled - 1}
            onClick={() => onMoveNext(item.id)}
            title={t('dashboard.move_next')}
            aria-label={t('dashboard.move_next')}
            className="p-1.5 rounded-xl bg-white dark:bg-dream-bg border border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface shadow-xs transition-colors disabled:opacity-35 disabled:cursor-not-allowed"
          >
            <ChevronRight size={15} />
          </button>
          <button
            type="button"
            disabled={disabled}
            onClick={() => onHide(item.id)}
            title={t('dashboard.hide_widget')}
            aria-label={t('dashboard.hide_widget')}
            className="p-1.5 rounded-xl bg-white dark:bg-dream-bg border border-red-200 dark:border-red-900/60 text-red-500 hover:bg-red-50 dark:hover:bg-red-900/30 shadow-xs transition-colors disabled:opacity-40"
          >
            <EyeOff size={15} />
          </button>
        </div>
      </div>

      {/* EN: Suppress widget internal pointer events so dragging or sorting never fires server/navigation actions.
          JA: 並べ替え操作中の誤クリックによる起動・停止やページ遷移を防ぐため内部操作を無効化する。 */}
      <div className="pointer-events-none select-none">{children}</div>
    </div>
  )
}

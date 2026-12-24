'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frame around a card while a page is being arranged: drag it, or use the buttons. Shared by the home screen and
 *     the server overview.
 * JA: 画面の配置を変えている間、カードを囲む枠。ドラッグまたはボタンで動かす。ホームとサーバーの「概要」で共用する。
 */
import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight, Columns2, GripVertical, RectangleHorizontal, type LucideIcon } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface ArrangeFrameProps {
  id: string
  name: string
  index: number
  count: number
  wide: boolean
  dragging: boolean
  over: boolean
  disabled?: boolean
  onMove: (delta: -1 | 1) => void
  onToggleWidth: () => void
  /** EN: Takes the card out of this list, such as hiding it. JA: 非表示にするなど、カードをこの一覧から外す操作。 */
  exit: { label: string; icon: LucideIcon; onSelect: () => void; showLabel?: boolean }
  onDragStart: () => void
  onDragOver: () => void
  onDrop: () => void
  onDragEnd: () => void
  children: ReactNode
}

const BUTTON = 'inline-flex min-h-11 min-w-11 items-center justify-center gap-1.5 rounded-2xl border border-line bg-white px-2.5 text-sm font-bold text-gray-700 shadow-xs transition-colors hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-35 dark:bg-well dark:text-gray-200 dark:hover:bg-dream-surface'

/** EN: Grid cell of a card, the same with and without the frame. JA: カードを置くマス目。枠の有無にかかわらず同じ幅にする。 */
export const arrangeCell = (wide: boolean): string => cn('min-w-0', wide ? 'md:col-span-2' : 'md:col-span-1')

export default function ArrangeFrame({
  id, name, index, count, wide, dragging, over, disabled = false, onMove, onToggleWidth, exit, onDragStart, onDragOver, onDrop, onDragEnd, children,
}: ArrangeFrameProps) {
  const { t } = useI18n()
  const Exit = exit.icon
  const Width = wide ? RectangleHorizontal : Columns2

  return (
    <div
      role="group"
      aria-label={name}
      draggable={!disabled}
      onDragStart={(event) => {
        event.dataTransfer.effectAllowed = 'move'
        event.dataTransfer.setData('text/plain', id)
        onDragStart()
      }}
      onDragOver={(event) => {
        event.preventDefault()
        event.stopPropagation()
        onDragOver()
      }}
      onDrop={(event) => {
        event.preventDefault()
        event.stopPropagation()
        onDrop()
      }}
      onDragEnd={onDragEnd}
      className={cn(
        arrangeCell(wide),
        'space-y-2.5 rounded-3xl border-2 p-2.5 shadow-sm transition-all',
        over
          ? 'border-pastel-pink bg-pastel-pink/15 ring-2 ring-pastel-pink/70 dark:border-dream-neon-pink dark:bg-dream-neon-pink/15 dark:ring-dream-neon-pink/60'
          : 'border-pastel-blue/50 bg-panel dark:border-dream-neon-blue/40',
        dragging && 'scale-[0.98] opacity-60',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        <div className="flex min-w-0 flex-1 basis-32 items-center gap-2">
          <GripVertical size={18} aria-hidden="true" className="hidden shrink-0 cursor-grab text-gray-500 active:cursor-grabbing dark:text-dream-neon-blue md:block" />
          <span className="shrink-0 rounded-full border border-line bg-white px-2.5 py-0.5 text-xs font-extrabold text-gray-700 dark:bg-well dark:text-gray-200">#{index + 1}</span>
          <span className="min-w-0 break-words text-sm font-extrabold text-gray-800 dark:text-white">{name}</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={disabled}
            aria-pressed={wide}
            onClick={onToggleWidth}
            aria-label={t('arrange.wide_name', { name })}
            title={t('arrange.toggle_width')}
            className={cn(BUTTON, 'hidden whitespace-nowrap md:inline-flex')}
          >
            <Width size={16} aria-hidden="true" /> {t(wide ? 'arrange.width_full' : 'arrange.width_half')}
          </button>
          <button type="button" disabled={disabled || index === 0} onClick={() => onMove(-1)} aria-label={t('arrange.move_prev', { name })} title={t('arrange.move_prev', { name })} className={BUTTON}>
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
          <button type="button" disabled={disabled || index >= count - 1} onClick={() => onMove(1)} aria-label={t('arrange.move_next', { name })} title={t('arrange.move_next', { name })} className={BUTTON}>
            <ChevronRight size={18} aria-hidden="true" />
          </button>
          <button type="button" disabled={disabled} onClick={exit.onSelect} aria-label={`${exit.label}: ${name}`} title={exit.label} className={BUTTON}>
            <Exit size={16} aria-hidden="true" /> {exit.showLabel && exit.label}
          </button>
        </div>
      </div>
      {/* EN: The card stays visible but cannot be used, so moving it never starts or stops a server.
              Phones show only its beginning, which keeps the list short enough to rearrange.
          JA: 動かしている間に起動・停止などを行わないよう、中身は見えるが操作できない状態にする。
              スマホでは中身の先頭だけを見せて、並べ替えやすい長さに収める。 */}
      <div inert className="pointer-events-none max-h-32 select-none overflow-hidden rounded-3xl md:max-h-none md:overflow-visible">{children}</div>
    </div>
  )
}

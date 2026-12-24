'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Arranges the cards of the server overview with buttons, or by dragging with a mouse.
 * JA: サーバーの「概要」のカードを、ボタンまたはマウスのドラッグで並べ替えるダイアログ。
 */
import { useState, type DragEvent } from 'react'
import { ArrowDown, ArrowUp, FoldVertical, GripVertical, Pin, RotateCcw } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import {
  defaultOverviewLayout, moveOverviewCard, OVERVIEW_PLACES, sameOverviewLayout, type OverviewCardId, type OverviewLayout, type OverviewPlace,
} from '@/lib/overviewLayout'
import { cn } from '@/lib/utils'

interface OverviewLayoutDialogProps {
  open: boolean
  layout: OverviewLayout
  /** EN: Cards that this server does not have. JA: このサーバーにはないカード。 */
  unavailable: ReadonlySet<OverviewCardId>
  onClose: () => void
  onSave: (layout: OverviewLayout) => void
}

const STEP = 'inline-flex min-h-11 min-w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/30 disabled:opacity-30 dark:text-gray-100 dark:hover:bg-dream-border/50'

export default function OverviewLayoutDialog(props: OverviewLayoutDialogProps) {
  return props.open ? <OpenLayoutDialog {...props} /> : null
}

function OpenLayoutDialog({ layout, unavailable, onClose, onSave }: OverviewLayoutDialogProps) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(layout)
  const [dragged, setDragged] = useState<OverviewCardId | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const move = (id: OverviewCardId, place: OverviewPlace, index: number) => setDraft((current) => moveOverviewCard(current, id, place, index))

  const dropZone = (place: OverviewPlace, index: number, key: string) => ({
    onDragOver: (event: DragEvent) => {
      if (!dragged) return
      event.preventDefault()
      event.stopPropagation()
      setOver(key)
    },
    onDrop: (event: DragEvent) => {
      if (!dragged) return
      event.preventDefault()
      event.stopPropagation()
      move(dragged, place, index)
      setDragged(null)
      setOver(null)
    },
  })

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t('overview.arrange')}
      description={t('overview.arrange_hint')}
      footer={(
        <>
          <button type="button" onClick={onClose} className="btn-plain min-h-11 px-4 text-sm">{t('common.cancel')}</button>
          <button type="button" onClick={() => onSave(draft)} className="btn-puffy min-h-11 px-6 text-sm">{t('common.save')}</button>
        </>
      )}
    >
      <div className="space-y-5">
        {OVERVIEW_PLACES.map((place) => {
          const cards = draft[place]
          const heading = t(`overview.place_${place}`)
          return (
            <section key={place} aria-label={heading} {...dropZone(place, cards.length, place)} className={cn('rounded-3xl surface-inset p-3', over === place && 'ring-2 ring-blue-400')}>
              <h3 className="px-1.5 pb-2 text-base font-extrabold text-gray-800 dark:text-white">{heading}</h3>
              {cards.length === 0 && <p className="px-1.5 py-3 text-sm text-gray-600 dark:text-gray-300">{t(`overview.place_${place}_empty`)}</p>}
              <ul className="space-y-1.5">
                {cards.map((id, index) => {
                  const name = t(`overview.card_${id}`)
                  const other: OverviewPlace = place === 'top' ? 'details' : 'top'
                  const Switch = place === 'top' ? FoldVertical : Pin
                  return (
                    <li
                      key={id}
                      draggable
                      onDragStart={(event) => {
                        event.dataTransfer.effectAllowed = 'move'
                        event.dataTransfer.setData('text/plain', id)
                        setDragged(id)
                      }}
                      onDragEnd={() => { setDragged(null); setOver(null) }}
                      {...dropZone(place, index, id)}
                      className={cn(
                        'flex flex-wrap items-center gap-x-1 rounded-2xl border border-line bg-white py-1 pl-3 pr-1 dark:bg-dream-surface',
                        dragged === id && 'opacity-50',
                        over === id && dragged !== id && 'ring-2 ring-blue-400',
                      )}
                    >
                      <GripVertical size={16} aria-hidden="true" className="hidden shrink-0 cursor-grab text-gray-500 dark:text-gray-300 sm:block" />
                      <span className="min-w-0 flex-1 basis-20 text-sm font-bold text-gray-800 dark:text-white">
                        {name}
                        {unavailable.has(id) && <span className="block text-xs font-medium text-gray-600 dark:text-gray-300">{t('overview.card_unavailable')}</span>}
                      </span>
                      <span className="ml-auto flex items-center">
                        <button type="button" disabled={index === 0} onClick={() => move(id, place, index - 1)} aria-label={t('overview.move_up', { name })} className={STEP}><ArrowUp size={18} aria-hidden="true" /></button>
                        <button type="button" disabled={index === cards.length - 1} onClick={() => move(id, place, index + 1)} aria-label={t('overview.move_down', { name })} className={STEP}><ArrowDown size={18} aria-hidden="true" /></button>
                        <button type="button" onClick={() => move(id, other, other === 'top' ? draft.top.length : 0)} aria-label={t(`overview.to_${other}_name`, { name })} className="inline-flex min-h-11 items-center gap-1.5 rounded-2xl px-2.5 text-sm font-bold text-blue-700 hover:bg-pastel-blue/30 dark:text-dream-neon-blue dark:hover:bg-dream-border/50">
                          <Switch size={16} aria-hidden="true" /> {t(`overview.to_${other}`)}
                        </button>
                      </span>
                    </li>
                  )
                })}
              </ul>
            </section>
          )
        })}
        <button type="button" disabled={sameOverviewLayout(draft, defaultOverviewLayout())} onClick={() => setDraft(defaultOverviewLayout())} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
          <RotateCcw size={16} aria-hidden="true" /> {t('overview.reset')}
          </button>
      </div>
    </Dialog>
  )
}

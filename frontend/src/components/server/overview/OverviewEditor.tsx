'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Arranges the cards of the server overview on the page itself. Both places are open side by side, and nothing is
 *     kept until it is saved.
 * JA: サーバーの「概要」のカードを、画面の上でそのまま並べ替える。2 つの置き場所を両方開いて表示し、保存するまで
 *     反映しない。
 */
import { useState, type DragEvent, type ReactNode } from 'react'
import { FoldVertical, Pin } from 'lucide-react'
import OverviewPresets from '@/components/server/overview/OverviewPresets'
import ArrangeBar, { ArrangeActions } from '@/components/ui/ArrangeBar'
import ArrangeFrame from '@/components/ui/ArrangeFrame'
import { useI18n } from '@/contexts/I18nContext'
import {
  moveOverviewCard, OVERVIEW_PLACES, OVERVIEW_PRESETS, presetOverviewLayout, toggleOverviewWidth, type OverviewCardId, type OverviewLayout, type OverviewPlace,
} from '@/lib/overviewLayout'
import { cn } from '@/lib/utils'

interface OverviewEditorProps {
  layout: OverviewLayout
  /** EN: Cards that this server does not have. JA: このサーバーにはないカード。 */
  unavailable: ReadonlySet<OverviewCardId>
  show: (id: OverviewCardId) => ReactNode
  onCancel: () => void
  onSave: (layout: OverviewLayout) => void
}

export default function OverviewEditor({ layout, unavailable, show, onCancel, onSave }: OverviewEditorProps) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(layout)
  const [dragged, setDragged] = useState<OverviewCardId | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const move = (id: OverviewCardId, place: OverviewPlace, index: number) => setDraft((current) => moveOverviewCard(current, id, place, index))
  const endDrag = () => {
    setDragged(null)
    setOver(null)
  }
  const drop = (place: OverviewPlace, index: number) => {
    if (dragged) move(dragged, place, index)
    endDrag()
  }

  return (
    <div className="space-y-5">
      <ArrangeBar
        label={t('overview.arrange')}
        hint={t('overview.arrange_hint')}
        presets={OVERVIEW_PRESETS.map((id) => ({ key: id, label: t(`overview.preset_${id}`), onSelect: () => setDraft(presetOverviewLayout(id)) }))}
      >
        <OverviewPresets draft={draft} onApply={setDraft} />
      </ArrangeBar>

      {OVERVIEW_PLACES.map((place) => {
        const cards = draft[place]
        const heading = t(`overview.place_${place}`)
        const other: OverviewPlace = place === 'top' ? 'details' : 'top'
        return (
          <section
            key={place}
            aria-label={heading}
            onDragOver={(event: DragEvent) => {
              if (!dragged) return
              event.preventDefault()
              setOver(place)
            }}
            onDrop={(event: DragEvent) => {
              event.preventDefault()
              drop(place, cards.length)
            }}
            className={cn('space-y-3 rounded-4xl border-2 border-dashed border-line p-3 sm:p-4', over === place && 'ring-2 ring-pastel-pink dark:ring-dream-neon-pink')}
          >
            <h2 className="px-1.5 text-lg font-extrabold text-gray-800 dark:text-white">{heading}</h2>
            {cards.length === 0 && <p className="px-1.5 py-6 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{t(`overview.place_${place}_empty`)}</p>}
            <div className="grid grid-cols-1 items-start gap-4 md:grid-cols-2">
              {cards.map((id, index) => (
                <ArrangeFrame
                  key={id}
                  id={id}
                  name={t(`overview.card_${id}`)}
                  index={index}
                  count={cards.length}
                  wide={draft.wide.includes(id)}
                  dragging={dragged === id}
                  over={over === id && dragged !== id}
                  onMove={(delta) => move(id, place, index + delta)}
                  onToggleWidth={() => setDraft((current) => toggleOverviewWidth(current, id))}
                  exit={{ label: t(`overview.to_${other}`), icon: place === 'top' ? FoldVertical : Pin, onSelect: () => move(id, other, other === 'top' ? draft.top.length : 0), showLabel: true }}
                  onDragStart={() => setDragged(id)}
                  onDragOver={() => dragged && setOver(id)}
                  onDrop={() => drop(place, index)}
                  onDragEnd={endDrag}
                >
                  {unavailable.has(id)
                    ? <p className="rounded-3xl surface-inset p-4 text-sm font-medium text-gray-700 dark:text-gray-200">{t('overview.card_unavailable')}</p>
                    : show(id)}
                </ArrangeFrame>
              ))}
            </div>
          </section>
        )
      })}
      <ArrangeActions onCancel={onCancel} onSave={() => onSave(draft)} />
    </div>
  )
}

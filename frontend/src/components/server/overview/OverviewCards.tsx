'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The cards of the server overview in the order the reader chose. The choice belongs to the account and applies
 *     to every server.
 * JA: サーバーの「概要」のカードを、利用者が決めた順に並べる。配置はアカウントごとに保存し、すべてのサーバーで使う。
 */
import { useMemo, useState, type ReactNode } from 'react'
import { LayoutList, Pin, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import ReportButton from '@/components/metrics/ReportButton'
import OverviewLayoutDialog from '@/components/server/overview/OverviewLayoutDialog'
import OverviewMetricCard, { isMetricCard, metricsMessageKey } from '@/components/server/overview/OverviewMetricCard'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { useI18n } from '@/contexts/I18nContext'
import type { useServerDetail } from '@/hooks/useServerDetail'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { defaultOverviewLayout, moveOverviewCard, normalizeOverviewLayout, sameOverviewLayout, type OverviewCardId, type OverviewLayout } from '@/lib/overviewLayout'

interface OverviewCardsProps {
  serverId: string
  detail: ReturnType<typeof useServerDetail>
  /** EN: Cards other than graphs; one that is null does not apply here. JA: グラフ以外のカード。null のカードは対象外。 */
  cards: Partial<Record<OverviewCardId, ReactNode>>
}

export default function OverviewCards({ serverId, detail, cards }: OverviewCardsProps) {
  const { t } = useI18n()
  const { preferences, update } = useUiPreferences()
  const [arranging, setArranging] = useState(false)
  const layout = useMemo(() => normalizeOverviewLayout(preferences.overview_layout), [preferences.overview_layout])
  const customized = !sameOverviewLayout(layout, defaultOverviewLayout())
  const unavailable = new Set([...layout.top, ...layout.details].filter((id) => !isMetricCard(id) && !cards[id]))

  const save = (next: OverviewLayout) => {
    setArranging(false)
    void update({ overview_layout: sameOverviewLayout(next, defaultOverviewLayout()) ? null : next })
  }
  const show = (id: OverviewCardId) => (isMetricCard(id) ? <OverviewMetricCard id={id} detail={detail} /> : cards[id])

  const top = layout.top.filter((id) => !unavailable.has(id))
  const details = layout.details.filter((id) => !unavailable.has(id))
  // EN: One message replaces the folded graphs when none of them can be drawn.
  // JA: グラフを 1 枚も描けないときは、折りたたみの中のグラフの代わりに、案内を 1 つだけ表示する。
  const message = detail.metricsLoading ? '' : metricsMessageKey(detail)
  const graphsMissing = Boolean(message) || detail.metricsLoading
  const shownDetails = graphsMissing ? details.filter((id) => !isMetricCard(id)) : details
  // EN: The first half fills the left column, so the order reads the same on a phone and on a computer.
  // JA: 前半を左の列に入れることで、スマホと PC のどちらでも同じ順に読めるようにする。
  const half = Math.ceil(top.length / 2)
  const columns = top.length > 1 ? [top.slice(0, half), top.slice(half)] : [top]

  return (
    <>
      {top.length > 0 && (
        <div className="grid items-start gap-6 xl:grid-cols-12">
          {columns.map((ids, column) => (
            <div key={column} className={`min-w-0 space-y-6 ${columns.length === 1 ? 'xl:col-span-12' : column === 0 ? 'xl:col-span-7' : 'xl:col-span-5'}`}>
              {ids.map((id) => <div key={id}>{show(id)}</div>)}
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2.5">
        {customized && (
          <button
            type="button"
            onClick={() => { save(defaultOverviewLayout()); toast.success(t('overview.reset_done')) }}
            className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm"
          >
            <RotateCcw size={16} aria-hidden="true" /> {t('overview.reset')}
          </button>
        )}
        <button type="button" onClick={() => setArranging(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <LayoutList size={16} aria-hidden="true" /> {t('overview.arrange')}
        </button>
        {!detail.metricsErrorKey && <ReportButton serverId={serverId} timezone={detail.timezone} />}
      </div>

      {details.length > 0 && (
        <AdvancedSection title={t('overview.details')} contents={details.map((id) => t(`overview.card_${id}`))}>
          <div className="grid items-start gap-x-4 gap-y-5 md:grid-cols-2">
            {shownDetails.map((id) => (
              <div key={id} className={id === 'basics' ? 'min-w-0 md:col-span-2' : 'min-w-0'}>
                {show(id)}
                <div className="flex justify-end pt-1">
                  <button
                    type="button"
                    onClick={() => save(moveOverviewCard(layout, id, 'top', 0))}
                    aria-label={t('overview.to_top_name', { name: t(`overview.card_${id}`) })}
                    className="inline-flex min-h-10 items-center gap-1.5 rounded-2xl px-3 text-sm font-bold text-blue-700 hover:bg-pastel-blue/40 dark:text-dream-neon-blue dark:hover:bg-dream-border/50"
                  >
                    <Pin size={15} aria-hidden="true" /> {t('overview.to_top')}
                  </button>
                </div>
              </div>
            ))}
          </div>
          {graphsMissing && details.length > shownDetails.length && (
            detail.metricsLoading
              ? <LoadingSpinner size="sm" className="py-6" />
              : <p role={detail.metricsErrorKey ? 'alert' : undefined} className="py-4 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{t(message)}</p>
          )}
        </AdvancedSection>
      )}
      <OverviewLayoutDialog open={arranging} layout={layout} unavailable={unavailable} onClose={() => setArranging(false)} onSave={save} />
    </>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The cards of the server overview in the order the reader chose. The choice belongs to the account and applies
 *     to every server.
 * JA: サーバーの「概要」のカードを、利用者が決めた順に並べる。配置はアカウントごとに保存し、すべてのサーバーで使う。
 */
import { useMemo, useState, type ReactNode } from 'react'
import { FileText, SlidersHorizontal } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import ReportDialog from '@/components/metrics/ReportDialog'
import OverviewEditor from '@/components/server/overview/OverviewEditor'
import { useServerPageActions } from '@/components/server/workspace/ServerPageActions'
import OverviewMetricCard, { isMetricCard, metricsMessageKey } from '@/components/server/overview/OverviewMetricCard'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { arrangeCell } from '@/components/ui/ArrangeFrame'
import { useI18n } from '@/contexts/I18nContext'
import type { useServerDetail } from '@/hooks/useServerDetail'
import { useUiPreferences } from '@/hooks/useUiPreferences'
import { defaultOverviewLayout, normalizeOverviewLayout, sameOverviewLayout, type OverviewCardId, type OverviewLayout } from '@/lib/overviewLayout'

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
  const [reporting, setReporting] = useState(false)
  const canReport = !detail.metricsErrorKey
  useServerPageActions(useMemo(() => [
    { key: 'report', label: t('analytics.report_title'), icon: FileText, onSelect: () => setReporting(true), hidden: arranging || !canReport },
    { key: 'arrange', label: t('overview.arrange'), icon: SlidersHorizontal, onSelect: () => setArranging(true), hidden: arranging },
  ], [t, arranging, canReport]))
  const layout = useMemo(() => normalizeOverviewLayout(preferences.overview_layout), [preferences.overview_layout])
  const unavailable = new Set([...layout.top, ...layout.details].filter((id) => !isMetricCard(id) && !cards[id]))
  const show = (id: OverviewCardId) => (isMetricCard(id) ? <OverviewMetricCard id={id} detail={detail} /> : cards[id])

  const save = async (next: OverviewLayout) => {
    setArranging(false)
    const saved = await update({ overview_layout: sameOverviewLayout(next, defaultOverviewLayout()) ? null : next })
    if (saved) toast.success(t('overview.saved'))
    else toast.error(t('common.error'))
  }

  if (arranging) {
    return <OverviewEditor layout={layout} unavailable={unavailable} show={show} onCancel={() => setArranging(false)} onSave={(next) => void save(next)} />
  }

  const top = layout.top.filter((id) => !unavailable.has(id))
  const details = layout.details.filter((id) => !unavailable.has(id))
  // EN: One message replaces the folded graphs when none of them can be drawn.
  // JA: グラフを 1 枚も描けないときは、折りたたみの中のグラフの代わりに、案内を 1 つだけ表示する。
  const message = detail.metricsLoading ? '' : metricsMessageKey(detail)
  const graphsMissing = Boolean(message) || detail.metricsLoading
  const shownDetails = graphsMissing ? details.filter((id) => !isMetricCard(id)) : details
  // EN: A card with nothing next to it takes the whole row. JA: 隣に並ぶカードがなければ、1 行をすべて使う。
  const grid = (ids: OverviewCardId[], gap: string) => (
    <div className={`grid grid-cols-1 items-start md:grid-cols-2 ${gap}`}>
      {ids.map((id) => <div key={id} className={arrangeCell(ids.length === 1 || layout.wide.includes(id))}>{show(id)}</div>)}
    </div>
  )

  return (
    <>
      {top.length > 0 && grid(top, 'gap-5')}

      {details.length > 0 && (
        <AdvancedSection title={t('overview.details')} contents={details.map((id) => t(`overview.card_${id}`))}>
          {shownDetails.length > 0 && grid(shownDetails, 'gap-4')}
          {graphsMissing && details.length > shownDetails.length && (
            detail.metricsLoading
              ? <LoadingSpinner size="sm" className="py-6" />
              : <p role={detail.metricsErrorKey ? 'alert' : undefined} className="py-4 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{t(message)}</p>
          )}
        </AdvancedSection>
      )}
      {reporting && <ReportDialog serverId={serverId} timezone={detail.timezone} onClose={() => setReporting(false)} />}
    </>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: People who reported problems, made suggestions, or supported the development.
 * JA: 不具合の報告や提案、開発の支援をしてくれた人を紹介するページ。
 */
import { useState } from 'react'
import Link from 'next/link'
import { ExternalLink } from 'lucide-react'
import CommunityStatus from '@/components/community/CommunityStatus'
import ContributorAvatar from '@/components/community/ContributorAvatar'
import { isSafeExternalUrl, type ContributorCategory, type ContributorsPageData } from '@/components/community/types'
import EmptyState from '@/components/ui/EmptyState'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { useCommunityData } from '@/hooks/useCommunityData'
import { resolveLocalizedText } from '@/lib/appInfo'

type FilterMode = 'all' | ContributorCategory
const SPONSORS_URL = 'https://github.com/sponsors/sectorsky'
const ISSUES_URL = 'https://github.com/sectorsky/SectorTail/issues'

export default function ContributorsPageView() {
  const { t, lang } = useI18n()
  const { data, error, reload } = useCommunityData<ContributorsPageData>('contributors')
  const [filter, setFilter] = useState<FilterMode>('all')
  if (!data) return <CommunityStatus error={error} onRetry={() => void reload()} />
  const contributors = data.contributors || []
  const shown = contributors.filter((entry) => filter === 'all' || entry.categories.includes(filter))
  const subtitle = resolveLocalizedText(data.subtitle, lang)
  const privacy = resolveLocalizedText(data.privacy_note, lang)

  return (
    <div className="space-y-5">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1 basis-72 space-y-1.5">
          <h2 className="text-2xl font-black text-gray-800 dark:text-white">{resolveLocalizedText(data.title, lang, t('community.contributors_title'))}</h2>
          {subtitle && <p className="max-w-3xl whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200">{subtitle}</p>}
        </div>
        <Link href="/support" className="btn-plain inline-flex min-h-11 items-center px-5 text-sm">{t('community.contributors_cta_support_page')}</Link>
      </section>

      {contributors.length === 0 ? (
        <EmptyState
          pose="wave"
          title={t('community.contributors_empty_title')}
          description={t('community.contributors_empty_desc')}
          actions={(
            <>
              <a href={SPONSORS_URL} target="_blank" rel="noopener noreferrer" className="btn-puffy inline-flex min-h-12 items-center gap-2 px-5 text-base">{t('community.contributors_cta_sponsor')} <ExternalLink size={17} aria-hidden="true" /></a>
              <a href={ISSUES_URL} target="_blank" rel="noopener noreferrer" className="btn-plain inline-flex min-h-12 items-center gap-2 px-5 text-base">{t('community.contributors_cta_issues')} <ExternalLink size={17} aria-hidden="true" /></a>
            </>
          )}
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <SegmentedTabs<FilterMode>
              label={t('community.contributors_title')}
              value={filter}
              onChange={setFilter}
              options={(['all', 'sponsor', 'issue'] as const).map((key) => ({ key, label: t(`community.contributors_filter_${key}`) }))}
            />
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('community.contributors_count', { count: shown.length })}</p>
          </div>
          {shown.length === 0 ? <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('community.contributors_empty_filtered')}</p> : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {shown.map((entry) => {
                const note = resolveLocalizedText(entry.note, lang)
                return (
                  <article key={entry.id} className="card-puffy space-y-3 p-5">
                    <div className="flex items-center gap-3.5">
                      <ContributorAvatar name={entry.name} avatar={entry.avatar} />
                      <div className="min-w-0">
                        <h3 className="break-words text-base font-extrabold text-gray-800 dark:text-white">
                          {isSafeExternalUrl(entry.url)
                            ? <a href={entry.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 hover:text-blue-600 dark:hover:text-dream-neon-blue">{entry.name} <ExternalLink size={15} aria-hidden="true" className="shrink-0" /></a>
                            : entry.name}
                        </h3>
                        <p className="text-sm text-gray-600 dark:text-gray-300">{entry.categories.map((key) => t(`community.contributors_badge_${key}`)).join(t('ui.list_separator'))}</p>
                      </div>
                    </div>
                    {note && <p className="whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200">{note}</p>}
                  </article>
                )
              })}
            </div>
          )}
        </>
      )}

      {privacy && (
        <section className="rounded-3xl bg-pastel-blue/15 p-5 dark:bg-dream-bg/60">
          <h2 className="text-base font-extrabold text-gray-800 dark:text-white">{t('community.contributors_privacy_heading')}</h2>
          <p className="mt-1 whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200">{privacy}</p>
        </section>
      )}
    </div>
  )
}

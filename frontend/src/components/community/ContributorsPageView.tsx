'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Externally editable contributors and sponsors showcase loaded from /api/community/contributors.
 * JA: /api/community/contributors 経由で外出し JSON から描画する貢献者・支援者紹介ページビュー。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Link from 'next/link'
import { Award, ExternalLink, Heart, MessageSquarePlus, RefreshCw, ShieldCheck, Sparkles } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ContributorAvatar from '@/components/community/ContributorAvatar'
import {
  isSafeExternalUrl,
  type ContributorCategory,
  type ContributorsPageData,
} from '@/components/community/types'
import { useI18n } from '@/contexts/I18nContext'
import { getApiBase } from '@/lib/api'
import { resolveLocalizedText } from '@/lib/appInfo'
import { extractErrorMessage } from '@/lib/utils'

type FilterMode = 'all' | ContributorCategory

const GITHUB_SPONSORS_URL = 'https://github.com/sponsors/sectorsky'
const GITHUB_ISSUES_URL = 'https://github.com/sectorsky/SectorTail/issues'

export default function ContributorsPageView() {
  const { t, lang } = useI18n()
  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  })
  const [data, setData] = useState<ContributorsPageData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<FilterMode>('all')

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${getApiBase()}/api/community/contributors`, { cache: 'no-store' })
      if (!res.ok) {
        let detail: unknown = null
        try { detail = (await res.json())?.detail } catch { /* noop */ }
        throw { response: { status: res.status, data: { detail } } }
      }
      const payload = (await res.json()) as ContributorsPageData
      setData(payload)
    } catch (err) {
      setError(extractErrorMessage(err, tRef.current('community.load_error'), tRef.current))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const contributors = useMemo(() => data?.contributors || [], [data])
  const filtered = useMemo(() => {
    if (filter === 'all') return contributors
    return contributors.filter((c) => c.categories.includes(filter))
  }, [contributors, filter])

  if (loading) {
    return (
      <div className="card-puffy flex min-h-[280px] items-center justify-center p-8">
        <LoadingSpinner message={t('common.loading')} />
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="card-puffy space-y-4 p-8 text-center">
        <p className="text-sm font-bold text-red-500 dark:text-dream-neon-pink">{error || t('community.load_error')}</p>
        <button
          type="button"
          onClick={() => { void loadData() }}
          className="btn-puffy inline-flex items-center gap-2 px-4 py-2 text-xs font-black text-gray-800 dark:text-white"
        >
          <RefreshCw size={14} />
          <span>{t('common.retry')}</span>
        </button>
      </div>
    )
  }

  const pageTitle = resolveLocalizedText(data.title, lang, t('community.contributors_title'))
  const subtitle = resolveLocalizedText(data.subtitle, lang)
  const privacyNote = resolveLocalizedText(data.privacy_note, lang)

  const filterTabs: { key: FilterMode; label: string }[] = [
    { key: 'all', label: t('community.contributors_filter_all') },
    { key: 'sponsor', label: t('community.contributors_filter_sponsor') },
    { key: 'issue', label: t('community.contributors_filter_issue') },
  ]

  return (
    <div className="space-y-6">
      <section className="card-puffy p-6 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-pastel-blue/40 px-3 py-1 text-xs font-black text-blue-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
              <Award size={13} />
              <span>{t('nav.contributors')}</span>
            </div>
            <h1 className="text-2xl font-black text-gray-800 dark:text-white sm:text-3xl">
              {pageTitle}
            </h1>
            {subtitle && (
              <p className="max-w-3xl whitespace-pre-line text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                {subtitle}
              </p>
            )}
          </div>
          <Link
            href="/support"
            className="btn-puffy inline-flex flex-shrink-0 items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-pastel-pink to-pastel-purple px-4 py-2.5 text-xs font-black text-gray-800 dark:from-dream-neon-pink/80 dark:to-dream-neon-purple/80 dark:text-white"
          >
            <Heart size={14} />
            <span>{t('community.contributors_cta_support_page')}</span>
          </Link>
        </div>

        {contributors.length > 0 && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-pastel-blue/20 pt-4 dark:border-dream-border">
            <div className="flex flex-wrap gap-1.5">
              {filterTabs.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setFilter(item.key)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-black transition-all ${
                    filter === item.key
                      ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:from-dream-neon-blue/80 dark:to-dream-neon-pink/80 dark:text-white'
                      : 'bg-white/60 text-gray-600 hover:bg-pastel-blue/20 dark:bg-dream-bg/60 dark:text-gray-300 dark:hover:bg-dream-surface'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
              {t('community.contributors_count', { count: filtered.length })}
            </p>
          </div>
        )}
      </section>

      {contributors.length === 0 ? (
        <section className="card-puffy space-y-5 p-8 text-center">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-br from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:from-dream-neon-blue/30 dark:to-dream-neon-pink/30 dark:text-white">
            <Sparkles size={28} />
          </div>
          <div className="mx-auto max-w-xl space-y-2">
            <h2 className="text-lg font-black text-gray-800 dark:text-white">
              {t('community.contributors_empty_title')}
            </h2>
            <p className="text-sm leading-relaxed text-gray-600 dark:text-gray-300">
              {t('community.contributors_empty_desc')}
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
            <a
              href={GITHUB_SPONSORS_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-puffy inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-pastel-pink to-pastel-purple px-5 py-2.5 text-xs font-black text-gray-800 dark:from-dream-neon-pink/80 dark:to-dream-neon-purple/80 dark:text-white"
            >
              <Heart size={14} />
              <span>{t('community.contributors_cta_sponsor')}</span>
              <ExternalLink size={13} />
            </a>
            <a
              href={GITHUB_ISSUES_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-puffy inline-flex items-center gap-2 rounded-2xl px-5 py-2.5 text-xs font-black text-gray-800 dark:text-white"
            >
              <MessageSquarePlus size={14} />
              <span>{t('community.contributors_cta_issues')}</span>
              <ExternalLink size={13} />
            </a>
          </div>
        </section>
      ) : filtered.length === 0 ? (
        <section className="card-puffy p-8 text-center text-sm font-bold text-gray-500 dark:text-gray-400">
          {t('community.contributors_empty_filtered')}
        </section>
      ) : (
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((entry) => {
            const noteText = resolveLocalizedText(entry.note, lang)
            const hasUrl = isSafeExternalUrl(entry.url)
            return (
              <article
                key={entry.id}
                className="card-puffy flex flex-col justify-between gap-3 p-5"
              >
                <div className="flex items-start gap-3.5">
                  <ContributorAvatar name={entry.name} avatar={entry.avatar} />
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex items-center gap-1.5">
                      {hasUrl ? (
                        <a
                          href={entry.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          title={t('community.contributors_visit_profile')}
                          className="inline-flex min-w-0 items-center gap-1 truncate text-base font-black text-gray-800 hover:text-blue-600 dark:text-white dark:hover:text-dream-neon-blue"
                        >
                          <span className="truncate">{entry.name}</span>
                          <ExternalLink size={12} className="flex-shrink-0" />
                        </a>
                      ) : (
                        <h3 className="truncate text-base font-black text-gray-800 dark:text-white">
                          {entry.name}
                        </h3>
                      )}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {entry.categories.includes('sponsor') && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-pastel-pink/45 px-2.5 py-0.5 text-[11px] font-black text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink">
                          <Heart size={10} />
                          <span>{t('community.contributors_badge_sponsor')}</span>
                        </span>
                      )}
                      {entry.categories.includes('issue') && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-pastel-blue/45 px-2.5 py-0.5 text-[11px] font-black text-blue-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
                          <Sparkles size={10} />
                          <span>{t('community.contributors_badge_issue')}</span>
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                {noteText && (
                  <p className="whitespace-pre-line border-t border-pastel-blue/15 pt-2.5 text-xs leading-relaxed text-gray-600 dark:border-dream-border/70 dark:text-gray-300">
                    {noteText}
                  </p>
                )}
              </article>
            )
          })}
        </section>
      )}

      {privacyNote && (
        <section className="card-puffy flex items-start gap-3 p-5">
          <ShieldCheck
            size={18}
            className="mt-0.5 flex-shrink-0 text-blue-500 dark:text-dream-neon-blue"
          />
          <div className="space-y-1">
            <h2 className="text-xs font-black text-gray-700 dark:text-gray-200">
              {t('community.contributors_privacy_heading')}
            </h2>
            <p className="whitespace-pre-line text-xs leading-relaxed text-gray-600 dark:text-gray-300">
              {privacyNote}
            </p>
          </div>
        </section>
      )}
    </div>
  )
}

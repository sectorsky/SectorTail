'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Externally editable donation and sponsorship page view loaded from /api/community/support.
 * JA: /api/community/support 経由で外出し JSON から描画する寄付・支援ページビュー。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { Award, CheckCircle2, ExternalLink, Heart, RefreshCw, Sparkles } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { isSafeExternalUrl, type SupportPageData } from '@/components/community/types'
import { useI18n } from '@/contexts/I18nContext'
import { getApiBase } from '@/lib/api'
import { resolveLocalizedText } from '@/lib/appInfo'
import { extractErrorMessage } from '@/lib/utils'

export default function SupportPageView() {
  const { t, lang } = useI18n()
  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  })
  const [data, setData] = useState<SupportPageData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${getApiBase()}/api/community/support`, { cache: 'no-store' })
      if (!res.ok) {
        let detail: unknown = null
        try { detail = (await res.json())?.detail } catch { /* noop */ }
        throw { response: { status: res.status, data: { detail } } }
      }
      const payload = (await res.json()) as SupportPageData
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

  const pageTitle = resolveLocalizedText(data.title, lang, t('community.support_title'))
  const subtitle = resolveLocalizedText(data.subtitle, lang)
  const intro = resolveLocalizedText(data.intro, lang)
  const recognitionNote = resolveLocalizedText(data.recognition_note, lang)
  const channels = (data.channels || []).filter((ch) => isSafeExternalUrl(ch.url))
  const usageItems = (data.usage_items || [])
    .map((item) => resolveLocalizedText(item, lang))
    .filter((text) => text.length > 0)

  return (
    <div className="space-y-6">
      <section className="card-puffy relative overflow-hidden p-6 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-pastel-pink/40 px-3 py-1 text-xs font-black text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink">
              <Heart size={13} className="fill-current" />
              <span>{t('nav.support')}</span>
            </div>
            <h1 className="text-2xl font-black text-gray-800 dark:text-white sm:text-3xl">
              {pageTitle}
            </h1>
            {subtitle && (
              <p className="text-sm font-bold text-gray-600 dark:text-gray-200">
                {subtitle}
              </p>
            )}
            {intro && (
              <p className="max-w-3xl whitespace-pre-line text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                {intro}
              </p>
            )}
          </div>
          <div className="flex h-16 w-16 flex-shrink-0 items-center justify-center rounded-3xl bg-gradient-to-br from-pastel-pink to-pastel-purple text-pink-700 shadow-btn dark:from-dream-neon-pink/30 dark:to-dream-neon-purple/30 dark:text-dream-neon-pink">
            <Heart size={30} />
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="flex items-center gap-2 px-1 text-base font-black text-gray-800 dark:text-white">
          <Sparkles size={17} className="text-pastel-pink dark:text-dream-neon-pink" />
          <span>{t('community.support_channels_heading')}</span>
        </h2>

        {channels.length === 0 ? (
          <div className="card-puffy p-6 text-center text-sm font-bold text-gray-500 dark:text-gray-400">
            {t('community.support_no_channels')}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {channels.map((ch) => {
              const name = resolveLocalizedText(ch.name, lang, ch.id)
              const desc = resolveLocalizedText(ch.description, lang)
              const badge = resolveLocalizedText(ch.badge, lang)
              return (
                <div
                  key={ch.id}
                  className={`card-puffy flex flex-col justify-between gap-4 p-5 ${
                    ch.primary
                      ? 'border-2 border-pastel-pink/70 dark:border-dream-neon-pink/50'
                      : ''
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-lg font-black text-gray-800 dark:text-white">{name}</h3>
                      {badge && (
                        <span className="rounded-full bg-pastel-pink/40 px-2.5 py-0.5 text-[11px] font-black text-pink-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink">
                          {badge}
                        </span>
                      )}
                    </div>
                    {desc && (
                      <p className="whitespace-pre-line text-sm leading-relaxed text-gray-600 dark:text-gray-300">
                        {desc}
                      </p>
                    )}
                  </div>
                  <div className="pt-1">
                    <a
                      href={ch.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className={
                        ch.primary
                          ? 'btn-puffy inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-pastel-pink to-pastel-purple px-4 py-2.5 text-sm font-black text-gray-800 dark:from-dream-neon-pink/80 dark:to-dream-neon-purple/80 dark:text-white'
                          : 'btn-puffy inline-flex w-full items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-sm font-black text-gray-800 dark:text-white'
                      }
                    >
                      <Heart size={15} />
                      <span>{t('community.support_open_channel')}</span>
                      <ExternalLink size={14} />
                    </a>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {usageItems.length > 0 && (
        <section className="card-puffy space-y-3 p-6">
          <h2 className="text-base font-black text-gray-800 dark:text-white">
            {t('community.support_usage_heading')}
          </h2>
          <ul className="space-y-2.5">
            {usageItems.map((item, idx) => (
              <li
                key={`usage-${idx}`}
                className="flex items-start gap-2.5 text-sm font-semibold text-gray-700 dark:text-gray-200"
              >
                <CheckCircle2
                  size={17}
                  className="mt-0.5 flex-shrink-0 text-emerald-500 dark:text-dream-neon-green"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card-puffy flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1.5">
          <h2 className="flex items-center gap-2 text-base font-black text-gray-800 dark:text-white">
            <Award size={17} className="text-pastel-purple dark:text-dream-neon-purple" />
            <span>{t('community.support_recognition_heading')}</span>
          </h2>
          {recognitionNote && (
            <p className="max-w-2xl whitespace-pre-line text-sm leading-relaxed text-gray-600 dark:text-gray-300">
              {recognitionNote}
            </p>
          )}
        </div>
        <Link
          href="/contributors"
          className="btn-puffy inline-flex flex-shrink-0 items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-xs font-black text-gray-800 dark:text-white"
        >
          <Award size={15} />
          <span>{t('community.support_view_contributors')}</span>
        </Link>
      </section>
    </div>
  )
}

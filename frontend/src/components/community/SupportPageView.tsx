'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Ways to support the development of SectorTail, and what the support is used for.
 * JA: SectorTail の開発を支援する方法と、支援の使いみちを紹介するページ。
 */
import Link from 'next/link'
import { ExternalLink } from 'lucide-react'
import CommunityStatus from '@/components/community/CommunityStatus'
import { isSafeExternalUrl, type SupportPageData } from '@/components/community/types'
import CastImage from '@/components/ui/CastImage'
import { useI18n } from '@/contexts/I18nContext'
import { useCommunityData } from '@/hooks/useCommunityData'
import { resolveLocalizedText } from '@/lib/appInfo'
import { cn } from '@/lib/utils'

const HEADING = 'text-lg font-extrabold text-gray-800 dark:text-white'
const TEXT = 'whitespace-pre-line text-sm leading-relaxed text-gray-700 dark:text-gray-200'

export default function SupportPageView() {
  const { t, lang } = useI18n()
  const { data, error, reload } = useCommunityData<SupportPageData>('support')
  if (!data) return <CommunityStatus error={error} onRetry={() => void reload()} />
  const text = (value: Record<string, string>, fallback = '') => resolveLocalizedText(value, lang, fallback)
  const channels = (data.channels || []).filter((channel) => isSafeExternalUrl(channel.url))
  const uses = (data.usage_items || []).map((item) => text(item)).filter(Boolean)
  const note = text(data.recognition_note)

  return (
    <div className="space-y-5">
      <section className="card-puffy flex flex-col items-center gap-5 p-6 text-center sm:flex-row sm:p-8 sm:text-left">
        <CastImage pose="wave" className="h-32 w-auto shrink-0" />
        <div className="space-y-2">
          <h2 className="text-2xl font-extrabold text-gray-800 dark:text-white">{text(data.title, t('community.support_title'))}</h2>
          {text(data.subtitle) && <p className="text-base font-bold text-gray-700 dark:text-gray-200">{text(data.subtitle)}</p>}
          {text(data.intro) && <p className={TEXT}>{text(data.intro)}</p>}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className={HEADING}>{t('community.support_channels_heading')}</h2>
        {channels.length === 0 ? <p className="card-puffy px-6 py-8 text-center text-sm font-medium text-gray-700 dark:text-gray-200">{t('community.support_no_channels')}</p> : (
          <ul className="grid gap-4 md:grid-cols-2">
            {channels.map((channel) => (
              <li key={channel.id} className="card-puffy flex flex-col gap-3 p-5">
                <h3 className="flex flex-wrap items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
                  {text(channel.name, channel.id)}
                  {text(channel.badge) && <span className="rounded-full bg-pastel-pink px-2.5 text-xs font-bold leading-5 text-ink">{text(channel.badge)}</span>}
                </h3>
                {text(channel.description) && <p className={cn(TEXT, 'flex-1')}>{text(channel.description)}</p>}
                <a href={channel.url} target="_blank" rel="noopener noreferrer" className={cn(channel.primary ? 'btn-puffy' : 'btn-plain', 'inline-flex min-h-11 items-center justify-center gap-2 px-5 text-sm')}>
                  {t('community.support_open_channel')} <ExternalLink size={16} aria-hidden="true" />
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>

      {uses.length > 0 && (
        <section className="card-puffy space-y-3 p-6">
          <h2 className={HEADING}>{t('community.support_usage_heading')}</h2>
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-gray-700 marker:text-pink-400 dark:text-gray-200">
            {uses.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      )}

      <section className="card-puffy flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="min-w-0 flex-1 basis-64 space-y-1.5">
          <h2 className={HEADING}>{t('community.support_recognition_heading')}</h2>
          {note && <p className={TEXT}>{note}</p>}
        </div>
        <Link href="/contributors" className="btn-plain inline-flex min-h-11 items-center px-5 text-sm">{t('community.support_view_contributors')}</Link>
      </section>
    </div>
  )
}

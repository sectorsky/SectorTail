'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: The opened catalogue item: one button installs the recommended version, and every other version is listed below.
 * JA: カタログで開いた項目の詳細。おすすめのバージョンはボタン 1 つで導入でき、ほかのバージョンは下の一覧から選べる。
 */
import { useState } from 'react'
import { ChevronDown, ChevronRight, Download, ExternalLink, Package } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import { cn, formatBytes, langToBcp47 } from '@/lib/utils'
import type { ModDetailData, ModVersionItem } from '@/types/mods'

interface ModDetailViewProps {
  selectedModId: string | null
  detailsLoading: boolean
  modDetails: ModDetailData | null
  sanitizedHtml: string
  onInstallClick: (v: ModVersionItem) => void
}

const RELEASE_TONES = {
  release: 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300',
  beta: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-dream-neon-yellow',
  alpha: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
} as const

const TAG_CLASS = 'rounded-lg bg-pastel-blue/20 px-1.5 py-0.5 text-xs font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-200'

function resolveReleaseKind(version: ModVersionItem): keyof typeof RELEASE_TONES | null {
  if (version.version_type === 'release' || version.release_type === 1) return 'release'
  if (version.version_type === 'beta' || version.release_type === 2) return 'beta'
  if (version.version_type === 'alpha' || version.release_type === 3) return 'alpha'
  return null
}

function primaryFileOf(version: ModVersionItem) {
  return version.files?.find((file) => file.primary) || version.files?.[0]
}

export default function ModDetailView({ selectedModId, detailsLoading, modDetails, sanitizedHtml, onInstallClick }: ModDetailViewProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [expandedLogIds, setExpandedLogIds] = useState<Record<string, boolean>>({})

  const formatPublishedDate = (iso: string) => {
    try {
      return new Intl.DateTimeFormat(locale, { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(iso))
    } catch {
      return iso
    }
  }

  const isDownloadable = (version: ModVersionItem) => {
    const file = primaryFileOf(version)
    return Boolean(file?.url) && file?.downloadable !== false && !version.external_only && !modDetails?.external_only
  }

  const websiteUrl = modDetails?.website_url?.trim() ?? ''
  const safeWebsiteUrl = /^https?:\/\//i.test(websiteUrl) ? websiteUrl : null
  const siteLabel = modDetails?.provider === 'curseforge' ? t('api.mods.open_in_curseforge') : t('mods.open_official_page')
  const downloadable = modDetails?.versions.filter(isDownloadable) ?? []
  const recommended = downloadable.find((version) => resolveReleaseKind(version) === 'release') ?? downloadable[0]

  const siteLink = safeWebsiteUrl && (
    <a href={safeWebsiteUrl} target="_blank" rel="noreferrer noopener" className="btn-plain inline-flex min-h-11 items-center justify-center gap-2 px-4 text-sm">
      <ExternalLink size={16} aria-hidden="true" />
      {siteLabel}
    </a>
  )

  return (
    <div className={cn('custom-scrollbar min-h-0 min-w-0 flex-1 flex-col overflow-y-auto overscroll-contain pr-1 md:flex', selectedModId ? 'flex' : 'hidden')}>
      {detailsLoading ? (
        <LoadingSpinner size="md" className="my-auto py-10" />
      ) : !modDetails ? (
        <p className="m-auto px-6 text-center text-sm text-gray-600 dark:text-gray-300">{t('api.mods.select_prompt')}</p>
      ) : (
        <div className="space-y-5">
          <div className="flex items-center gap-4">
            {modDetails.icon_url ? (
              <img src={modDetails.icon_url} alt="" className="h-16 w-16 shrink-0 rounded-2xl border border-pastel-blue/30 object-cover dark:border-dream-border" />
            ) : (
              <span className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                <Package size={30} aria-hidden="true" />
              </span>
            )}
            <div className="min-w-0 flex-1">
              <h3 className="text-xl font-black leading-snug text-gray-800 dark:text-white">{modDetails.title}</h3>
              <p className="text-sm text-gray-600 dark:text-gray-300">
                {[
                  modDetails.author && t('api.mods.by_author', { author: modDetails.author }),
                  modDetails.downloads !== undefined && t('mods.download_count', { count: modDetails.downloads.toLocaleString() }),
                ].filter(Boolean).join(' ・ ')}
              </p>
              {(modDetails.premium || modDetails.external_only) && (
                <p className="mt-1 flex flex-wrap gap-1.5">
                  {modDetails.premium && <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-800 dark:bg-amber-900/40 dark:text-dream-neon-yellow">{t('mods.paid_badge')}</span>}
                  {modDetails.external_only && <span className="rounded-full bg-pastel-pink/30 px-2.5 py-0.5 text-xs font-bold text-rose-800 dark:bg-dream-bg dark:text-dream-neon-pink">{t('mods.external_badge')}</span>}
                </p>
              )}
            </div>
          </div>

          {modDetails.external_only && (
            <p className="rounded-2xl border border-amber-300/70 bg-amber-50 px-4 py-3 text-sm font-bold text-amber-900 dark:border-amber-700/50 dark:bg-amber-900/20 dark:text-dream-neon-yellow">
              {t('mods.external_only_notice')}
            </p>
          )}

          <div className="flex flex-wrap gap-2.5">
            {recommended && (
              <button type="button" onClick={() => onInstallClick(recommended)} className="btn-puffy inline-flex min-h-11 items-center justify-center gap-2 px-5 text-sm">
                <Download size={17} aria-hidden="true" />
                {t('mods.install_recommended')}
              </button>
            )}
            {siteLink}
          </div>

          <div
            className="prose max-h-72 max-w-none overflow-y-auto rounded-2xl border border-pastel-blue/30 bg-white p-4 text-sm dark:prose-invert dark:border-dream-border dark:bg-dream-bg/50"
            dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
          />

          <section className="space-y-2.5">
            <h4 className="text-base font-extrabold text-gray-800 dark:text-white">{t('api.mods.compatible_versions')}</h4>
            {modDetails.versions.map((version) => {
              const kind = resolveReleaseKind(version)
              const size = primaryFileOf(version)?.size ?? version.file_length
              const downloads = version.downloads ?? version.download_count
              const expanded = Boolean(expandedLogIds[version.id])
              return (
                <article key={version.id} className="rounded-2xl border border-pastel-blue/30 p-3.5 dark:border-dream-border">
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="min-w-0 flex-1 basis-52 space-y-1">
                      <p className="flex flex-wrap items-center gap-2">
                        <span className="min-w-0 break-words text-sm font-bold text-gray-800 dark:text-white">{version.name}</span>
                        {kind && <span className={cn('rounded-full px-2.5 py-0.5 text-xs font-bold', RELEASE_TONES[kind])}>{t(`mods.release_${kind}`)}</span>}
                      </p>
                      <p className="text-xs text-gray-600 dark:text-gray-300">
                        {[
                          version.date_published && formatPublishedDate(version.date_published),
                          size && formatBytes(size),
                          downloads != null && t('mods.download_count', { count: downloads.toLocaleString() }),
                        ].filter(Boolean).join(' ・ ')}
                      </p>
                      <p className="flex flex-wrap gap-1.5">
                        {version.loaders?.slice(0, 3).map((loader) => <span key={loader} className={TAG_CLASS}>{loader}</span>)}
                        {version.game_versions?.slice(0, 3).map((item) => <span key={item} className={TAG_CLASS}>{item}</span>)}
                      </p>
                    </div>
                    {isDownloadable(version) ? (
                      <button type="button" onClick={() => onInstallClick(version)} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
                        <Download size={16} aria-hidden="true" />
                        {t('mods.install')}
                      </button>
                    ) : siteLink}
                  </div>
                  {version.changelog && (
                    <div className="mt-2">
                      <button
                        type="button"
                        aria-expanded={expanded}
                        onClick={() => setExpandedLogIds((current) => ({ ...current, [version.id]: !current[version.id] }))}
                        className="inline-flex min-h-8 items-center gap-1 text-sm font-bold text-blue-700 hover:underline dark:text-dream-neon-blue"
                      >
                        {expanded ? <ChevronDown size={15} aria-hidden="true" /> : <ChevronRight size={15} aria-hidden="true" />}
                        {t('api.mods.version_changelog')}
                      </button>
                      {expanded && (
                        <pre className="mt-1 max-h-48 overflow-y-auto whitespace-pre-wrap rounded-xl bg-pastel-blue/10 p-3 text-xs text-gray-700 dark:bg-dream-bg dark:text-gray-200">{version.changelog}</pre>
                      )}
                    </div>
                  )}
                </article>
              )
            })}
            {modDetails.versions.length === 0 && <p className="py-4 text-center text-sm text-gray-600 dark:text-gray-300">{t('api.mods.no_compatible_versions')}</p>}
          </section>
        </div>
      )}
    </div>
  )
}

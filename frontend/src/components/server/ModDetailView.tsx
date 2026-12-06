'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Detailed mod information panel rendering sanitized markdown descriptions, rich version badges, and changelogs.
 * JA: サニタイズ済み説明文、詳細バージョン情報バッジ、および変更履歴を描画する MOD 詳細ビュー。
 */

import React, { useState } from 'react'
import { Package, Download, ExternalLink, ChevronDown, ChevronRight } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { langToBcp47 } from '@/lib/utils'
import { ModDetailData, ModVersionItem } from '@/types/mods'

interface ModDetailViewProps {
  selectedModId: string | null
  detailsLoading: boolean
  modDetails: ModDetailData | null
  sanitizedHtml: string
  onInstallClick: (v: ModVersionItem) => void
}

function formatBytes(bytes?: number): string {
  if (!bytes || bytes <= 0) return ''
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function resolveReleaseKind(v: ModVersionItem): 'release' | 'beta' | 'alpha' | null {
  if (v.version_type === 'release' || v.release_type === 1) return 'release'
  if (v.version_type === 'beta' || v.release_type === 2) return 'beta'
  if (v.version_type === 'alpha' || v.release_type === 3) return 'alpha'
  return null
}

export default function ModDetailView({
  selectedModId,
  detailsLoading,
  modDetails,
  sanitizedHtml,
  onInstallClick,
}: ModDetailViewProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [expandedLogIds, setExpandedLogIds] = useState<Record<string, boolean>>({})

  const formatPublishedDate = (iso: string) => {
    try {
      return new Intl.DateTimeFormat(locale, {
        timeZone: timezone,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date(iso))
    } catch {
      return iso
    }
  }

  const renderVersionAction = (v: ModVersionItem) => {
    const primaryFile = v.files?.find((f) => f.primary) || v.files?.[0]
    const isDownloadable = primaryFile
      ? primaryFile.downloadable !== false && Boolean(primaryFile.url) && !v.external_only && !modDetails?.external_only
      : false

    if (isDownloadable) {
      return (
        <button
          type="button"
          onClick={() => onInstallClick(v)}
          className="btn-puffy p-2 text-gray-800 dark:text-gray-900 hover:opacity-90 rounded-xl transition-colors flex-shrink-0 ml-2"
          title={t('mods.install')}
        >
          <Download size={18} />
        </button>
      )
    }

    const safeWebsiteUrl =
      modDetails?.website_url && /^https?:\/\//i.test(modDetails.website_url.trim())
        ? modDetails.website_url.trim()
        : null
    if (safeWebsiteUrl) {
      return (
        <a
          href={safeWebsiteUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="btn-puffy p-2 text-rose-700 dark:text-rose-900 hover:opacity-90 rounded-xl transition-colors flex-shrink-0 ml-2 inline-flex items-center"
          title={modDetails?.provider === 'curseforge' ? t('api.mods.open_in_curseforge') : t('mods.open_official_page')}
        >
          <ExternalLink size={18} />
        </a>
      )
    }
    return null
  }

  return (
    <div
      className={`w-full md:w-1/2 md:flex-1 h-full overflow-y-auto p-4 sm:p-5 flex-col ${
        selectedModId ? 'flex' : 'hidden md:flex'
      }`}
    >
      {detailsLoading ? (
        <div className="h-full flex items-center justify-center">
          <LoadingSpinner size="md" className="py-8" />
        </div>
      ) : modDetails ? (
        <div className="space-y-4 flex flex-col h-full min-h-0">
          <div className="flex gap-3 sm:gap-4 items-center flex-shrink-0">
            {modDetails.icon_url ? (
              <img
                src={modDetails.icon_url}
                alt={modDetails.title}
                className="w-14 h-14 sm:w-16 sm:h-16 rounded-2xl object-cover flex-shrink-0 border border-pastel-blue/20 dark:border-dream-border"
              />
            ) : (
              <div className="w-14 h-14 sm:w-16 sm:h-16 rounded-2xl bg-pastel-blue/20 dark:bg-dream-surface flex items-center justify-center flex-shrink-0">
                <Package size={32} className="text-blue-600 dark:text-dream-neon-blue" />
              </div>
            )}
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base sm:text-xl font-black text-gray-800 dark:text-gray-100 truncate">
                  {modDetails.title}
                </h2>
                {modDetails.premium && (
                  <span className="rounded-full bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-dream-neon-yellow px-2 py-0.5 text-[10px] font-black uppercase">
                    {t('mods.paid_badge')}
                  </span>
                )}
                {modDetails.external_only && (
                  <span className="rounded-full bg-pastel-pink/25 text-rose-700 dark:bg-rose-500/20 dark:text-dream-neon-pink px-2 py-0.5 text-[10px] font-black uppercase">
                    {t('mods.external_badge')}
                  </span>
                )}
              </div>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {modDetails.author && `${t('api.mods.by_author', { author: modDetails.author })} • `}
                {modDetails.downloads !== undefined && `${modDetails.downloads.toLocaleString()} DL`}
              </p>
            </div>
          </div>

          {modDetails.external_only && (
            <div className="rounded-2xl border border-amber-300/60 bg-amber-50/80 dark:border-amber-700/40 dark:bg-amber-900/20 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-bold text-amber-800 dark:text-dream-neon-yellow">
                {t('mods.external_only_notice')}
              </span>
              {modDetails.website_url && /^https?:\/\//i.test(modDetails.website_url.trim()) && (
                <a
                  href={modDetails.website_url.trim()}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="btn-puffy inline-flex items-center gap-1 px-3 py-1 text-xs font-black text-gray-800"
                >
                  <ExternalLink size={13} />
                  <span>{t('mods.open_official_page')}</span>
                </a>
              )}
            </div>
          )}

          <div
            className="prose dark:prose-invert max-w-none text-xs sm:text-sm bg-white dark:bg-dream-surface p-3.5 sm:p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border max-h-56 md:max-h-64 overflow-y-auto flex-shrink-0"
            dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
          />

          <h3 className="font-bold border-b border-pastel-blue/20 dark:border-dream-border pb-1.5 text-sm sm:text-base text-gray-800 dark:text-gray-100 flex-shrink-0">
            {t('api.mods.compatible_versions')}
          </h3>
          <div className="space-y-2 flex-1 overflow-y-auto min-h-0">
            {modDetails.versions.map((v) => {
              const kind = resolveReleaseKind(v)
              const primaryFile = v.files?.find((f) => f.primary) || v.files?.[0]
              const sizeStr = formatBytes(primaryFile?.size ?? v.file_length)
              const dlCount = v.downloads ?? v.download_count
              const isExpanded = Boolean(expandedLogIds[v.id])
              const badgeTone =
                kind === 'release'
                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                  : kind === 'beta'
                    ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                    : 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
              return (
                <div
                  key={v.id}
                  className="p-2.5 sm:p-3 bg-white dark:bg-dream-surface rounded-2xl border border-pastel-blue/20 dark:border-dream-border space-y-1.5"
                >
                  <div className="flex justify-between items-start gap-2">
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <p className="font-bold text-xs sm:text-sm text-gray-800 dark:text-gray-200 truncate">{v.name}</p>
                        {kind && (
                          <span className={`rounded-full px-2 py-0.5 text-[10px] font-black uppercase ${badgeTone}`}>
                            {kind}
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-gray-500 dark:text-gray-400">
                        {v.date_published && <span>{formatPublishedDate(v.date_published)}</span>}
                        {sizeStr && <span>• {sizeStr}</span>}
                        {dlCount != null && <span>• {dlCount.toLocaleString()} DL</span>}
                        {v.loaders?.slice(0, 3).map((ldr) => (
                          <span key={ldr} className="rounded-lg bg-pastel-blue/15 px-1.5 py-0.5 text-[10px] font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
                            {ldr}
                          </span>
                        ))}
                        {v.game_versions?.slice(0, 3).map((gv) => (
                          <span key={gv} className="rounded-lg bg-pastel-pink/15 px-1.5 py-0.5 text-[10px] font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-300">
                            {gv}
                          </span>
                        ))}
                      </div>
                    </div>
                    {renderVersionAction(v)}
                  </div>
                  {v.changelog && (
                    <div>
                      <button
                        type="button"
                        onClick={() => setExpandedLogIds((cur) => ({ ...cur, [v.id]: !cur[v.id] }))}
                        className="inline-flex items-center gap-1 text-[11px] font-bold text-pastel-blue hover:underline dark:text-dream-neon-blue"
                      >
                        {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                        <span>{t('api.mods.version_changelog')}</span>
                      </button>
                      {isExpanded && (
                        <pre className="mt-1 max-h-32 overflow-y-auto whitespace-pre-wrap rounded-xl bg-pastel-blue/5 p-2 text-[11px] text-gray-600 dark:bg-dream-bg dark:text-gray-300">
                          {v.changelog}
                        </pre>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
            {modDetails.versions.length === 0 && (
              <div className="text-xs sm:text-sm text-gray-500 dark:text-gray-400 py-4 text-center">
                {t('api.mods.no_compatible_versions')}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="h-full flex items-center justify-center text-gray-400 dark:text-gray-500 font-bold text-sm">
          {t('api.mods.select_prompt')}
        </div>
      )}
    </div>
  )
}

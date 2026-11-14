'use client'

/**
 * EN: Detailed mod information panel rendering sanitized markdown descriptions, gallery, and versions.
 * JA: サニタイズ済み Markdown 説明文、ギャラリー、およびバージョン一覧を描画する MOD 詳細ビュー。
 */

import React from 'react'
import { Package, Download, ExternalLink } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { ModDetailData, ModVersionItem } from '@/types/mods'

interface ModDetailViewProps {
  selectedModId: string | null
  detailsLoading: boolean
  modDetails: ModDetailData | null
  sanitizedHtml: string
  onInstallClick: (v: ModVersionItem) => void
}

export default function ModDetailView({
  selectedModId,
  detailsLoading,
  modDetails,
  sanitizedHtml,
  onInstallClick,
}: ModDetailViewProps) {
  const { t } = useI18n()

  const renderVersionAction = (v: ModVersionItem) => {
    const primaryFile = v.files?.find((f) => f.primary) || v.files?.[0]
    const isDownloadable = primaryFile ? primaryFile.downloadable !== false && Boolean(primaryFile.url) : false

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
          title={t('api.mods.open_in_curseforge')}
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
              <h2 className="text-base sm:text-xl font-black text-gray-800 dark:text-gray-100 truncate">
                {modDetails.title}
              </h2>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {modDetails.author && `${t('api.mods.by_author', { author: modDetails.author })} • `}
                {modDetails.downloads !== undefined && `${modDetails.downloads.toLocaleString()} DL`}
              </p>
            </div>
          </div>

          {/* 安全にサニタイズされた HTML / マークダウン説明文 */}
          <div
            className="prose dark:prose-invert max-w-none text-xs sm:text-sm bg-white dark:bg-dream-surface p-3.5 sm:p-4 rounded-2xl border border-pastel-blue/20 dark:border-dream-border max-h-56 md:max-h-64 overflow-y-auto flex-shrink-0"
            dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
          />

          <h3 className="font-bold border-b border-pastel-blue/20 dark:border-dream-border pb-1.5 text-sm sm:text-base text-gray-800 dark:text-gray-100 flex-shrink-0">
            {t('api.mods.compatible_versions')}
          </h3>
          <div className="space-y-2 flex-1 overflow-y-auto min-h-0">
            {modDetails.versions.map((v) => (
              <div
                key={v.id}
                className="p-2.5 sm:p-3 bg-white dark:bg-dream-surface rounded-2xl border border-pastel-blue/20 dark:border-dream-border flex justify-between items-center"
              >
                <div className="min-w-0 flex-1">
                  <p className="font-bold text-xs sm:text-sm text-gray-800 dark:text-gray-200 truncate">{v.name}</p>
                  {v.date_published && (
                    <p className="text-[11px] text-gray-500 dark:text-gray-400">
                      {new Date(v.date_published).toLocaleDateString()}
                    </p>
                  )}
                </div>
                {renderVersionAction(v)}
              </div>
            ))}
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

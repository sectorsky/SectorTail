'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Finds mods, plugins, and modpacks in the online catalogues and installs them with what they depend on.
 * JA: Mod・プラグイン・Modpack をオンラインで探し、必要な前提 Mod と一緒に導入するダイアログ。
 */

import { useEffect, useMemo, useRef } from 'react'
import { ChevronLeft, Package } from 'lucide-react'
import DOMPurify from 'dompurify'
import { marked } from 'marked'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import Dialog from '@/components/ui/Dialog'
import { useModSearch } from '@/hooks/useModSearch'
import { cn } from '@/lib/utils'
import ModInstallConfirmDialog from '@/components/server/ModInstallConfirmDialog'
import ModSearchFilters from '@/components/server/ModSearchFilters'
import ModDetailView from '@/components/server/ModDetailView'

interface ModSearchModalProps {
  serverId: string
  serverVersion?: string
  serverType?: string
  onClose: () => void
  onInstalled: () => void
}

export default function ModSearchModal({
  serverId,
  serverVersion: propVersion,
  serverType,
  onClose,
  onInstalled,
}: ModSearchModalProps) {
  const { t } = useI18n()

  const {
    provider,
    setProvider,
    projectType,
    setProjectType,
    query,
    setQuery,
    hits,
    loading,
    loadingMore,
    totalHits,
    sort,
    setSort,
    category,
    setCategory,
    envClient,
    setEnvClient,
    envServer,
    setEnvServer,
    filterLoader,
    setFilterLoader,
    version,
    serverVersion,
    availableVersions,
    isServerVersionOnly,
    toggleServerVersionOnly,
    handleVersionChange,
    selectedModId,
    setSelectedModId,
    modDetails,
    detailsLoading,
    confirmVersion,
    setConfirmVersion,
    installing,
    resolvedDeps,
    resolvingDeps,
    depSelection,
    isClientOnly,
    search,
    fetchDetails,
    handleInstallClick,
    toggleDep,
    confirmInstall,
  } = useModSearch(serverId, onInstalled, propVersion, serverType)

  const effectiveServerVersion = propVersion || serverVersion
  const sentinelRef = useRef<HTMLLIElement>(null)

  // EN: Load the next page when the end of the list scrolls into view.
  // JA: 一覧の末尾が見えたら、続きを読み込む。
  useEffect(() => {
    const sentinel = sentinelRef.current
    if (!sentinel) return

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && !loading && !loadingMore && hits.length < totalHits) {
          search(true)
        }
      },
      { threshold: 0.1 }
    )

    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [loading, loadingMore, hits.length, totalHits, search])

  // EN: Convert Modrinth Markdown and sanitize third-party HTML while permitting safe URI schemes only.
  // JA: Modrinth Markdown の変換結果および外部 HTML を安全な URI スキームのみ許可してサニタイズする。
  const sanitizedHtml = useMemo(() => {
    if (!modDetails) return ''
    try {
      const sanitizeConfig = { ALLOWED_URI_REGEXP: /^(?:https?:|mailto:|#)/i }
      if (provider === 'curseforge' || provider === 'spigotmc') {
        const raw = modDetails.body || modDetails.description || ''
        return DOMPurify.sanitize(raw, sanitizeConfig)
      } else {
        const rawMarkdown = modDetails.body || modDetails.description || ''
        const parsed = marked.parse(rawMarkdown, { async: false }) as string
        return DOMPurify.sanitize(parsed, sanitizeConfig)
      }
    } catch {
      return ''
    }
  }, [modDetails, provider])

  const goBack = confirmVersion ? () => setConfirmVersion(null) : selectedModId ? () => setSelectedModId(null) : null

  return (
    <Dialog
      open
      fill
      size="xl"
      onClose={onClose}
      closeOnBackdrop={false}
      title={confirmVersion ? t('api.mods.confirm_install') : t('mods.catalogue_title')}
      eyebrow={goBack && (
        <button
          type="button"
          onClick={goBack}
          disabled={installing}
          className={cn('-ml-2 inline-flex min-h-10 items-center gap-1 rounded-xl px-2 text-sm font-bold text-blue-700 hover:bg-pastel-blue/20 disabled:opacity-50 dark:text-dream-neon-blue', !confirmVersion && 'md:hidden')}
        >
          <ChevronLeft size={18} aria-hidden="true" />
          {confirmVersion ? t('common.back') : t('api.mods.back_to_list')}
        </button>
      )}
    >
      {confirmVersion ? (
        <ModInstallConfirmDialog
          modDetails={modDetails}
          confirmVersion={confirmVersion}
          resolvingDeps={resolvingDeps}
          resolvedDeps={resolvedDeps}
          depSelection={depSelection}
          toggleDep={toggleDep}
          onConfirm={confirmInstall}
          onCancel={() => setConfirmVersion(null)}
          installing={installing}
          isClientOnly={isClientOnly}
        />
      ) : (
        <div className="flex min-h-0 flex-1 gap-6">
          {/* EN: Phones show either the list or the opened item; wider screens show both.
              JA: スマホでは一覧か詳細の片方だけを、広い画面では両方を表示する。 */}
          <div className={cn('custom-scrollbar min-h-0 w-full flex-col gap-4 overflow-y-auto overscroll-contain pr-1 md:flex md:w-[26rem] md:shrink-0', selectedModId ? 'hidden' : 'flex')}>
            <ModSearchFilters
              provider={provider}
              setProvider={setProvider}
              projectType={projectType}
              setProjectType={setProjectType}
              query={query}
              setQuery={setQuery}
              onSearch={() => search(false)}
              effectiveServerVersion={effectiveServerVersion}
              isServerVersionOnly={isServerVersionOnly}
              toggleServerVersionOnly={toggleServerVersionOnly}
              version={version}
              handleVersionChange={handleVersionChange}
              availableVersions={availableVersions}
              sort={sort}
              setSort={setSort}
              category={category}
              setCategory={setCategory}
              envServer={envServer}
              setEnvServer={setEnvServer}
              envClient={envClient}
              setEnvClient={setEnvClient}
              filterLoader={filterLoader}
              setFilterLoader={setFilterLoader}
            />

            {loading ? (
              <LoadingSpinner size="md" className="py-10" />
            ) : hits.length > 0 ? (
              <ul className="space-y-2">
                {hits.map((hit) => (
                  <li key={hit.id}>
                    <button
                      type="button"
                      onClick={() => fetchDetails(hit.id)}
                      aria-pressed={selectedModId === hit.id}
                      className={cn(
                        'flex w-full items-center gap-3 rounded-2xl border-2 p-3 text-left transition-colors',
                        selectedModId === hit.id
                          ? 'border-blue-400 bg-pastel-blue/20 dark:border-dream-neon-blue dark:bg-dream-bg/60'
                          : 'border-pastel-blue/30 hover:bg-pastel-blue/10 dark:border-dream-border dark:hover:bg-dream-bg/50',
                      )}
                    >
                      {hit.icon_url ? (
                        <img src={hit.icon_url} alt="" className="h-12 w-12 shrink-0 rounded-xl object-cover" />
                      ) : (
                        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                          <Package size={22} aria-hidden="true" />
                        </span>
                      )}
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-base font-bold text-gray-800 dark:text-white">{hit.title}</span>
                        <span className="line-clamp-2 text-sm text-gray-600 dark:text-gray-300">{hit.description}</span>
                        <span className="mt-0.5 block truncate text-xs text-gray-500 dark:text-gray-400">
                          {[hit.author && t('api.mods.by_author', { author: hit.author }), hit.downloads !== undefined && t('mods.download_count', { count: hit.downloads.toLocaleString() })].filter(Boolean).join(' ・ ')}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
                {hits.length < totalHits && (
                  <li ref={sentinelRef} className="flex min-h-10 items-center justify-center py-3">
                    {loadingMore && <LoadingSpinner size="sm" className="py-0" />}
                  </li>
                )}
              </ul>
            ) : (
              <p className="px-4 py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('mods.catalogue_empty')}</p>
            )}
          </div>

          <ModDetailView
            selectedModId={selectedModId}
            detailsLoading={detailsLoading}
            modDetails={modDetails}
            sanitizedHtml={sanitizedHtml}
            onInstallClick={handleInstallClick}
          />
        </div>
      )}
    </Dialog>
  )
}

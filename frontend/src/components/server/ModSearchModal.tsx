'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modrinth / CurseForge mod discovery and installation modal with live search and dependency resolution.
 * JA: リアルタイム検索と依存関係自動解決を備えた Modrinth / CurseForge MOD 検索・導入モーダル。
 */

import React, { useMemo, useRef, useEffect } from 'react'
import { motion } from 'framer-motion'
import { Search, X, Package, ChevronLeft } from 'lucide-react'
import DOMPurify from 'dompurify'
import { marked } from 'marked'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useModSearch } from '@/hooks/useModSearch'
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
  const sentinelRef = useRef<HTMLDivElement>(null)

  // 無限スクロールの検知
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-2 sm:p-4">
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-5xl h-[92vh] flex flex-col bg-white dark:bg-dream-surface overflow-hidden"
      >
        {/* モーダルヘッダー */}
        <div className="flex items-center justify-between p-3.5 sm:p-4 border-b border-pastel-blue/20 dark:border-dream-border flex-shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            {!confirmVersion && selectedModId && (
              <button
                type="button"
                onClick={() => setSelectedModId(null)}
                className="md:hidden inline-flex items-center gap-1 px-3 py-1.5 rounded-2xl font-bold text-xs bg-white dark:bg-dream-surface border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 shadow-btn hover:bg-pastel-blue/10 hover:-translate-y-0.5 active:translate-y-0 transition-all select-none mr-1 flex-shrink-0"
                title={t('api.mods.back_to_list')}
              >
                <ChevronLeft size={16} className="text-blue-600 dark:text-dream-neon-blue" />
                <span>{t('api.mods.back_to_list')}</span>
              </button>
            )}
            <h2 className="text-lg sm:text-xl font-black text-gray-800 dark:text-gray-100 flex items-center gap-2 truncate">
              <Search className="text-blue-600 dark:text-dream-neon-blue flex-shrink-0" size={20} />
              <span className="truncate">
                {confirmVersion
                  ? t('api.mods.confirm_install')
                  : selectedModId && modDetails
                  ? modDetails.title
                  : t('common.search')}
              </span>
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-full hover:bg-gray-100 dark:hover:bg-white/5 transition-colors flex-shrink-0 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
          >
            <X size={20} />
          </button>
        </div>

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
          <div className="flex-1 overflow-hidden flex flex-col md:flex-row relative">
            {/* 左側: 検索パネル & 一覧 (スマホで Mod 選択時は非表示) */}
            <div
              className={`w-full md:w-1/2 md:max-w-md lg:max-w-lg flex flex-col h-full md:border-r border-pastel-blue/20 dark:border-dream-border overflow-y-auto p-3 sm:p-4 space-y-3.5 ${
                selectedModId ? 'hidden md:flex' : 'flex'
              }`}
            >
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

              {/* 検索結果一覧 */}
              {loading ? (
                <div className="p-8 flex justify-center">
                  <LoadingSpinner size="md" className="py-8" />
                </div>
              ) : hits.length > 0 ? (
                <div className="space-y-2.5">
                  {hits.map((h) => (
                    <div
                      key={h.id}
                      onClick={() => fetchDetails(h.id)}
                      className={`p-2.5 rounded-2xl border cursor-pointer transition-colors ${
                        selectedModId === h.id
                          ? 'border-pastel-blue dark:border-dream-border bg-pastel-blue/15 dark:bg-dream-surface'
                          : 'border-pastel-blue/30 dark:border-dream-border hover:bg-pastel-blue/5 dark:hover:bg-white/5'
                      }`}
                    >
                      <div className="flex gap-2.5 items-center">
                        {h.icon_url ? (
                          <img
                            src={h.icon_url}
                            alt={h.title}
                            className="w-11 h-11 rounded-xl object-cover flex-shrink-0"
                          />
                        ) : (
                          <div className="w-11 h-11 rounded-xl bg-pastel-blue/20 dark:bg-dream-surface flex items-center justify-center flex-shrink-0">
                            <Package size={22} className="text-blue-600 dark:text-dream-neon-blue" />
                          </div>
                        )}
                        <div className="flex-1 min-w-0">
                          <h3 className="font-bold text-gray-800 dark:text-gray-200 text-sm truncate">{h.title}</h3>
                          <p className="text-xs text-gray-500 dark:text-gray-400 line-clamp-2">{h.description}</p>
                          <div className="text-[11px] text-gray-400 dark:text-gray-500 flex gap-2 mt-1">
                            {h.author && <span>{t('api.mods.by_author', { author: h.author })}</span>}
                            {h.downloads !== undefined && <span>• {h.downloads.toLocaleString()} DL</span>}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}

                  {/* 無限スクロール用センチネル & 自動ローディング表示 */}
                  {hits.length < totalHits && (
                    <div ref={sentinelRef} className="py-3 flex justify-center items-center w-full min-h-[36px]">
                      {loadingMore && (
                        <LoadingSpinner size="sm" className="py-0" />
                      )}
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-8 text-center text-gray-400 dark:text-gray-500 font-bold text-sm">
                  {t('common.empty')}
                </div>
              )}
            </div>

            {/* 右側: Mod 詳細ビュー (スマホで Mod 選択時は全画面化) */}
            <ModDetailView
              selectedModId={selectedModId}
              detailsLoading={detailsLoading}
              modDetails={modDetails}
              sanitizedHtml={sanitizedHtml}
              onInstallClick={handleInstallClick}
            />
          </div>
        )}
      </motion.div>
    </div>
  )
}

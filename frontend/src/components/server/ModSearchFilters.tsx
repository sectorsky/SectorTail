'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Mod search filters panel controlling loaders, game versions, project types, and categories.
 * JA: MOD ローダー、対象バージョン、プロジェクト種別、およびカテゴリを絞り込む検索フィルター。
 */

import React from 'react'
import { Search, Check } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import type { ModProvider } from '@/types/mods'

const MODRINTH_CATEGORIES = [
  'adventure',
  'cursed',
  'decoration',
  'economy',
  'equipment',
  'food',
  'game-mechanics',
  'library',
  'magic',
  'management',
  'minigame',
  'mobs',
  'optimization',
  'social',
  'storage',
  'technology',
  'transportation',
  'utility',
  'worldgen',
]

interface ModSearchFiltersProps {
  provider: ModProvider
  setProvider: (p: ModProvider) => void
  projectType: 'auto' | 'modpack'
  setProjectType: (pt: 'auto' | 'modpack') => void
  query: string
  setQuery: (q: string) => void
  onSearch: () => void
  effectiveServerVersion: string
  isServerVersionOnly: boolean
  toggleServerVersionOnly: () => void
  version: string
  handleVersionChange: (v: string) => void
  availableVersions: string[]
  sort: string
  setSort: (s: string) => void
  category: string
  setCategory: (c: string) => void
  envServer: string
  setEnvServer: (es: string) => void
  envClient: string
  setEnvClient: (ec: string) => void
  filterLoader: boolean
  setFilterLoader: (fl: boolean) => void
}

export default function ModSearchFilters({
  provider,
  setProvider,
  projectType,
  setProjectType,
  query,
  setQuery,
  onSearch,
  effectiveServerVersion,
  isServerVersionOnly,
  toggleServerVersionOnly,
  version,
  handleVersionChange,
  availableVersions,
  sort,
  setSort,
  category,
  setCategory,
  envServer,
  setEnvServer,
  envClient,
  setEnvClient,
  filterLoader,
  setFilterLoader,
}: ModSearchFiltersProps) {
  const { t } = useI18n()

  return (
    <div className="space-y-3">
      {/* EN: Provider & project type switcher. / JA: プロバイダ・プロジェクト種別切り替え。 */}
      <div className="flex flex-col gap-2">
        <div className="grid grid-cols-2 gap-1.5">
          {(
            [
              { id: 'modrinth', label: 'Modrinth' },
              { id: 'curseforge', label: 'CurseForge' },
              { id: 'hangar', label: 'Hangar' },
              { id: 'spigotmc', label: 'SpigotMC' },
            ] as const
          ).map((item) => (
            <button
              key={item.id}
              type="button"
              className={`btn-puffy py-1.5 px-2 font-bold text-xs transition-colors ${
                provider === item.id
                  ? 'text-gray-900 dark:text-dream-bg ring-2 ring-blue-500/40 dark:ring-dream-neon-blue/60'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
              onClick={() => setProvider(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        {(provider === 'modrinth' || provider === 'curseforge') && (
          <div className="flex gap-2">
            <button
              type="button"
              className={`btn-puffy flex-1 py-1 text-xs font-bold transition-colors ${
                projectType === 'auto'
                  ? 'text-gray-900 dark:text-dream-bg ring-2 ring-blue-500/40 dark:ring-dream-neon-blue/60'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
              onClick={() => setProjectType('auto')}
            >
              {t('api.mods.toggle_mod')}
            </button>
            <button
              type="button"
              className={`btn-puffy flex-1 py-1 text-xs font-bold transition-colors ${
                projectType === 'modpack'
                  ? 'text-gray-900 dark:text-dream-bg ring-2 ring-blue-500/40 dark:ring-dream-neon-blue/60'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
              onClick={() => setProjectType('modpack')}
            >
              {t('api.mods.toggle_modpack')}
            </button>
          </div>
        )}
      </div>

      {/* 検索入力 & 実行ボタン */}
      <div className="flex flex-col gap-2">
        <div className="flex gap-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t('common.search')}
            className="flex-1 px-3.5 py-1.5 rounded-xl bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border focus:outline-none focus:ring-2 focus:ring-pastel-blue/50 font-bold text-sm"
          />
          <button type="button" onClick={onSearch} className="btn-puffy px-3 py-1.5 text-gray-800 dark:text-gray-900" title={t('common.search')}>
            <Search size={18} />
          </button>
        </div>

        {/* バージョンセレクタ & サーバーバージョントグル */}
        <div className="flex flex-wrap items-center gap-2">
          {effectiveServerVersion && (
            <button
              type="button"
              onClick={toggleServerVersionOnly}
              className={`btn-puffy px-2.5 py-1 text-xs font-bold inline-flex items-center gap-1 transition-all ${
                isServerVersionOnly
                  ? 'text-gray-900 dark:text-dream-bg ring-2 ring-blue-500/40 dark:ring-dream-neon-blue/60 shadow-sm'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
            >
              <Check size={14} className={isServerVersionOnly ? 'opacity-100' : 'opacity-0'} />
              <span>{t('api.mods.filter_server_version', { version: effectiveServerVersion })}</span>
            </button>
          )}

          <select
            value={version}
            onChange={(e) => handleVersionChange(e.target.value)}
            className="px-2.5 py-1 rounded-lg text-xs bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border font-bold dark:text-gray-200"
          >
            <option value="">{t('api.mods.all_versions')}</option>
            {effectiveServerVersion && (
              <option value={effectiveServerVersion}>
                {t('api.mods.current_server_badge', { version: effectiveServerVersion })}
              </option>
            )}
            {availableVersions
              .filter((v) => v !== effectiveServerVersion)
              .slice(0, 35)
              .map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
          </select>
        </div>

        {/* ソート & カテゴリ & 環境絞り込み */}
        <div className="flex flex-wrap gap-2">
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="px-2.5 py-1 rounded-lg text-xs bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border font-bold dark:text-gray-200"
          >
            <option value="relevance">{t('api.mods.sort_relevance')}</option>
            <option value="downloads">{t('api.mods.sort_downloads')}</option>
            <option value="updated">{t('api.mods.sort_updated')}</option>
            <option value="newest">{t('api.mods.sort_newest')}</option>
          </select>

          {provider === 'modrinth' && (
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="px-2.5 py-1 rounded-lg text-xs bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border font-bold dark:text-gray-200 max-w-[130px]"
            >
              <option value="">{t('api.mods.all_categories')}</option>
              {MODRINTH_CATEGORIES.map((cat) => {
                const langKey = `api.mods.category_${cat.replace(/-/g, '_')}`
                return (
                  <option key={cat} value={cat}>
                    {t(langKey) || cat}
                  </option>
                )
              })}
            </select>
          )}

          {provider === 'modrinth' && (
            <>
              <select
                value={envServer}
                onChange={(e) => setEnvServer(e.target.value)}
                className="px-2 py-1 rounded-lg text-xs bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border font-bold dark:text-gray-200 max-w-[130px]"
              >
                <option value="">{t('api.mods.env_server')}</option>
                <option value="compatible">{t('api.mods.env_compatible')}</option>
                <option value="required">{t('api.mods.env_required')}</option>
                <option value="optional">{t('api.mods.env_optional')}</option>
                <option value="unsupported">{t('api.mods.env_unsupported')}</option>
              </select>
              <select
                value={envClient}
                onChange={(e) => setEnvClient(e.target.value)}
                className="px-2 py-1 rounded-lg text-xs bg-gray-50 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border font-bold dark:text-gray-200 max-w-[110px]"
              >
                <option value="">{t('api.mods.env_client')}</option>
                <option value="required">{t('api.mods.env_required')}</option>
                <option value="optional">{t('api.mods.env_optional')}</option>
                <option value="unsupported">{t('api.mods.env_unsupported')}</option>
              </select>
            </>
          )}
          {provider === 'curseforge' && (
            <button
              type="button"
              onClick={() => setFilterLoader(!filterLoader)}
              aria-pressed={filterLoader}
              className={`btn-puffy px-2.5 py-1 text-xs font-bold inline-flex items-center gap-1 transition-all ${
                filterLoader
                  ? 'text-gray-900 dark:text-dream-bg ring-2 ring-blue-500/40 dark:ring-dream-neon-blue/60 shadow-sm'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
            >
              <Check size={14} className={filterLoader ? 'opacity-100' : 'opacity-0'} />
              <span>{t('api.mods.filter_loader_curseforge')}</span>
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

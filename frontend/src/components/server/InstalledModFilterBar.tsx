'use client'

/**
 * EN: Filter and sorting toolbar for installed server mods, plugins, and update availability.
 * JA: インストール済み MOD・プラグインの検索、ステータス絞り込み、および並び替えツールバー。
 */

import React from 'react'
import { Search, X, Filter, ArrowUpDown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

export type ModStatusFilter = 'all' | 'enabled' | 'disabled' | 'updates'
export type ModSortOption = 'name_asc' | 'name_desc' | 'size_desc' | 'size_asc'

interface InstalledModFilterBarProps {
  searchQuery: string
  setSearchQuery: (q: string) => void
  statusFilter: ModStatusFilter
  setStatusFilter: (f: ModStatusFilter) => void
  sortBy: ModSortOption
  setSortBy: (s: ModSortOption) => void
  totalCount: number
  filteredCount: number
}

export default function InstalledModFilterBar({
  searchQuery,
  setSearchQuery,
  statusFilter,
  setStatusFilter,
  sortBy,
  setSortBy,
  totalCount,
  filteredCount,
}: InstalledModFilterBarProps) {
  const { t } = useI18n()

  const filterTabs: { id: ModStatusFilter; label: string }[] = [
    { id: 'all', label: t('api.mods.filter_all') },
    { id: 'enabled', label: t('api.mods.filter_enabled') },
    { id: 'disabled', label: t('api.mods.filter_disabled') },
    { id: 'updates', label: t('api.mods.filter_updates') },
  ]

  return (
    <div className="card-puffy p-3 sm:p-4 space-y-3 bg-white dark:bg-dream-surface">
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
        {/* 検索入力欄 */}
        <div className="relative flex-1">
          <Search
            size={16}
            className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 dark:text-gray-500 pointer-events-none"
          />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t('api.mods.search_installed_placeholder')}
            className="w-full pl-9 pr-8 py-2 rounded-xl text-sm font-bold bg-pastel-blue/10 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border text-gray-800 dark:text-gray-100 placeholder:text-gray-400 dark:placeholder:text-gray-500 focus:outline-none focus:border-pastel-blue dark:focus:border-dream-neon-blue"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 p-0.5 rounded-full"
            >
              <X size={14} />
            </button>
          )}
        </div>

        {/* ソートセレクタ */}
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <div className="relative flex items-center">
            <ArrowUpDown size={14} className="absolute left-3 text-gray-400 dark:text-gray-500 pointer-events-none" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as ModSortOption)}
              className="pl-8 pr-7 py-2 rounded-xl text-xs sm:text-sm font-bold bg-pastel-blue/10 dark:bg-black/20 border border-pastel-blue/30 dark:border-dream-border text-gray-700 dark:text-gray-200 focus:outline-none appearance-none cursor-pointer"
            >
              <option value="name_asc">{t('api.mods.sort_name_asc')}</option>
              <option value="name_desc">{t('api.mods.sort_name_desc')}</option>
              <option value="size_desc">{t('api.mods.sort_size_desc')}</option>
              <option value="size_asc">{t('api.mods.sort_size_asc')}</option>
            </select>
          </div>
        </div>
      </div>

      {/* ステータス絞り込みタブ & 件数表示 */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-pastel-blue/15 dark:border-dream-border">
        <div className="flex flex-wrap items-center gap-1.5">
          <div className="flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-400 mr-1 hidden sm:flex">
            <Filter size={13} />
          </div>
          {filterTabs.map((tab) => {
            const isActive = statusFilter === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStatusFilter(tab.id)}
                className={`px-3 py-1 rounded-xl text-xs font-bold transition-all ${
                  isActive
                    ? 'btn-puffy bg-pastel-blue/20 dark:bg-dream-neon-blue/20 text-gray-800 dark:text-dream-bg border-pastel-blue/50 dark:border-dream-neon-blue'
                    : 'text-gray-600 dark:text-gray-400 hover:bg-pastel-blue/10 dark:hover:bg-white/5'
                }`}
              >
                {tab.label}
              </button>
            )
          })}
        </div>

        <div className="text-xs font-bold text-gray-500 dark:text-gray-400 ml-auto">
          {filteredCount === totalCount ? (
            <span>{t('api.mods.count_total', { count: totalCount })}</span>
          ) : (
            <span>{t('api.mods.count_filtered', { filtered: filteredCount, total: totalCount })}</span>
          )}
        </div>
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search, status filter, and sort order for the installed mods and plugins.
 * JA: 導入済みの Mod・プラグインの検索、状態での絞り込み、並べ替え。
 */
import { Search, X } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs, { type SegmentedOption } from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'

export type ModStatusFilter = 'all' | 'enabled' | 'disabled' | 'updates'
export type ModSortOption = 'name_asc' | 'name_desc' | 'size_desc' | 'size_asc'

const SORT_OPTIONS: ModSortOption[] = ['name_asc', 'name_desc', 'size_desc', 'size_asc']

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
  searchQuery, setSearchQuery, statusFilter, setStatusFilter, sortBy, setSortBy, totalCount, filteredCount,
}: InstalledModFilterBarProps) {
  const { t } = useI18n()
  const filters: SegmentedOption<ModStatusFilter>[] = [
    { key: 'all', label: t('api.mods.filter_all') },
    { key: 'enabled', label: t('api.mods.filter_enabled') },
    { key: 'disabled', label: t('api.mods.filter_disabled') },
    { key: 'updates', label: t('api.mods.filter_updates') },
  ]

  return (
    <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
      <div className="relative min-w-0 flex-1">
        <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
        <input
          type="text"
          value={searchQuery}
          onChange={(event) => setSearchQuery(event.target.value)}
          aria-label={t('api.mods.search_installed_placeholder')}
          placeholder={t('api.mods.search_installed_placeholder')}
          className={`${INPUT_CLASS} pl-11 pr-11`}
        />
        {searchQuery && (
          <button type="button" onClick={() => setSearchQuery('')} aria-label={t('common.clear')} className="absolute right-1 top-1/2 inline-flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-xl text-gray-500 hover:text-gray-800 dark:text-gray-300 dark:hover:text-white">
            <X size={17} aria-hidden="true" />
          </button>
        )}
      </div>
      <SegmentedTabs size="small" label={t('api.mods.filter_label')} value={statusFilter} onChange={setStatusFilter} options={filters} />
      <div className="flex items-center gap-3">
        <select
          value={sortBy}
          onChange={(event) => setSortBy(event.target.value as ModSortOption)}
          aria-label={t('mods.sort_label')}
          className={`${INPUT_CLASS} min-w-0 flex-1 text-sm lg:w-auto`}
        >
          {SORT_OPTIONS.map((option) => <option key={option} value={option}>{t(`api.mods.sort_${option}`)}</option>)}
        </select>
        <span className="shrink-0 text-sm font-bold tabular-nums text-gray-600 dark:text-gray-300">
          {filteredCount === totalCount
            ? t('api.mods.count_total', { count: totalCount })
            : t('api.mods.count_filtered', { filtered: filteredCount, total: totalCount })}
        </span>
      </div>
    </div>
  )
}

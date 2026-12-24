'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search box and status, category, and tag filters for the server list.
 * JA: サーバー一覧の検索欄と、状態・カテゴリ・タグの絞り込み。
 */
import { Search, X } from 'lucide-react'
import type { ServerFilterValues } from '@/hooks/useServerFilters'
import { useI18n } from '@/contexts/I18nContext'
import { SERVER_CATEGORIES } from '@/lib/serverTypes'
import { cn } from '@/lib/utils'

const STATUSES = ['running', 'stopped', 'starting', 'stopping', 'crashed', 'lost'] as const
const FIELD =
  'min-h-11 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-white'

interface ServerFilterBarProps {
  values: ServerFilterValues
  tags: string[]
  active: boolean
  onChange: (patch: Partial<ServerFilterValues>) => void
  onReset: () => void
  onClose: () => void
}

export default function ServerFilterBar({ values, tags, active, onChange, onReset, onClose }: ServerFilterBarProps) {
  const { t } = useI18n()
  return (
    <section aria-label={t('servers.filter_title')} className="card-puffy space-y-3 p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-base font-extrabold text-gray-800 dark:text-white">{t('servers.filter_title')}</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label={t('servers.filter_close')}
          title={t('servers.filter_close')}
          className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-2xl text-gray-500 hover:bg-pastel-blue/20 dark:text-gray-300 dark:hover:bg-dream-border/40"
        >
          <X size={20} aria-hidden="true" />
        </button>
      </div>
      <div className="grid gap-2.5 sm:grid-cols-[minmax(12rem,1fr)_auto_auto]">
        <label className="relative block">
          <span className="sr-only">{t('servers.filter_search_placeholder')}</span>
          <Search size={17} aria-hidden="true" className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={values.search}
            onChange={(event) => onChange({ search: event.target.value })}
            placeholder={t('servers.filter_search_placeholder')}
            className={cn(FIELD, 'w-full pl-10')}
          />
        </label>
        <select aria-label={t('servers.filter_status_all')} value={values.status} onChange={(event) => onChange({ status: event.target.value })} className={FIELD}>
          <option value="">{t('servers.filter_status_all')}</option>
          {STATUSES.map((status) => (
            <option key={status} value={status}>{t(`server.status.${status}`)}</option>
          ))}
        </select>
        <select aria-label={t('servers.filter_category_all')} value={values.category} onChange={(event) => onChange({ category: event.target.value })} className={FIELD}>
          <option value="">{t('servers.filter_category_all')}</option>
          {SERVER_CATEGORIES.map((category) => (
            <option key={category} value={category}>{t(`server.category.${category}`)}</option>
          ))}
        </select>
      </div>
      {(tags.length > 0 || active) && (
        <div className="flex flex-wrap items-center gap-2">
          {tags.map((tag) => {
            const selected = values.tag === tag
            return (
              <button
                key={tag}
                type="button"
                aria-pressed={selected}
                onClick={() => onChange({ tag: selected ? '' : tag })}
                className={cn(
                  'min-h-9 rounded-full border-2 px-3.5 text-sm font-bold transition-colors',
                  selected
                    ? 'border-pastel-purple bg-pastel-purple/40 text-purple-900 dark:border-dream-neon-purple dark:bg-dream-neon-purple/25 dark:text-white'
                    : 'border-pastel-blue/40 bg-white text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200',
                )}
              >
                #{tag}
              </button>
            )
          })}
          {active && (
            <button type="button" onClick={onReset} className="btn-plain ml-auto inline-flex min-h-9 items-center px-4 py-1.5 text-sm">
              {t('servers.filter_reset')}
            </button>
          )}
        </div>
      )}
    </section>
  )
}

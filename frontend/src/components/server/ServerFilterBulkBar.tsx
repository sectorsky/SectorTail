'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Multi-axis filter bar and permission-aware bulk lifecycle action bar for the servers list page.
 * JA: サーバー一覧画面向けの検索・状態・カテゴリ・タグ絞り込みおよび権限考慮型一括電源操作バー。
 */

import { CheckSquare, Play, RotateCcw, Search, Square, SquareCheck, Tag, X } from 'lucide-react'
import { useState } from 'react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import { SERVER_CATEGORIES } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

interface ServerFilterBulkBarProps {
  search: string
  onSearchChange: (v: string) => void
  statusFilter: string
  onStatusFilterChange: (v: string) => void
  categoryFilter: string
  onCategoryFilterChange: (v: string) => void
  tagFilter: string
  onTagFilterChange: (v: string) => void
  allTags: string[]
  visibleServers: MinecraftServer[]
  selectedIds: Set<string>
  onSelectAllVisible: () => void
  onClearSelection: () => void
  onBulkAction: (action: 'start' | 'stop' | 'restart') => Promise<void>
  bulkBusy: boolean
  canBulkStart: boolean
  canBulkStop: boolean
  canBulkRestart: boolean
}

const INPUT_CLS =
  'rounded-2xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-bold text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'

/**
 * EN: Render search/status/category/tag filters alongside multi-select batch lifecycle buttons.
 * JA: 検索・ステータス・カテゴリ・タグフィルタと複数選択一括起動/停止/再起動バーを描画する。
 */
export default function ServerFilterBulkBar({
  search,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  categoryFilter,
  onCategoryFilterChange,
  tagFilter,
  onTagFilterChange,
  allTags,
  visibleServers,
  selectedIds,
  onSelectAllVisible,
  onClearSelection,
  onBulkAction,
  bulkBusy,
  canBulkStart,
  canBulkStop,
  canBulkRestart,
}: ServerFilterBulkBarProps) {
  const { t } = useI18n()
  const [confirmAction, setConfirmAction] = useState<'start' | 'stop' | 'restart' | null>(null)
  const hasFilters = Boolean(search || statusFilter || categoryFilter || tagFilter)
  const allVisibleSelected =
    visibleServers.length > 0 && visibleServers.every((s) => selectedIds.has(s.id))

  return (
    <div className="card-puffy space-y-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[180px] flex-1 lg:max-w-md">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={t('servers.filter_search_placeholder')}
            className={`${INPUT_CLS} w-full pl-8`}
          />
        </div>
        <select value={statusFilter} onChange={(e) => onStatusFilterChange(e.target.value)} className={INPUT_CLS}>
          <option value="">{t('servers.filter_status_all')}</option>
          {(['running', 'stopped', 'starting', 'stopping', 'crashed', 'lost'] as const).map((st) => (
            <option key={st} value={st}>{t(`server.status.${st}`) || st}</option>
          ))}
        </select>
        <select value={categoryFilter} onChange={(e) => onCategoryFilterChange(e.target.value)} className={INPUT_CLS}>
          <option value="">{t('servers.filter_category_all')}</option>
          {SERVER_CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>{t(`server.category.${cat}`) || cat}</option>
          ))}
        </select>
        {hasFilters && (
          <button
            type="button"
            onClick={() => {
              onSearchChange('')
              onStatusFilterChange('')
              onCategoryFilterChange('')
              onTagFilterChange('')
            }}
            className="inline-flex items-center gap-1 rounded-2xl border border-pastel-pink/40 bg-pastel-pink/15 px-3 py-1.5 text-xs font-bold text-gray-700 hover:bg-pastel-pink/25 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            <X size={13} />
            <span>{t('servers.filter_reset')}</span>
          </button>
        )}
      </div>

      {allTags.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-[11px] font-bold text-gray-400">
            <Tag size={12} /> {t('servers.filter_tags')}:
          </span>
          {allTags.map((tg) => {
            const active = tagFilter === tg
            return (
              <button
                key={tg}
                type="button"
                onClick={() => onTagFilterChange(active ? '' : tg)}
                className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold transition ${
                  active
                    ? 'border-pastel-purple bg-pastel-purple/25 text-purple-800 dark:border-dream-neon-purple dark:bg-dream-neon-purple/25 dark:text-white'
                    : 'border-pastel-blue/30 bg-white/80 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                }`}
              >
                {tg}
              </button>
            )
          })}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-pastel-blue/20 pt-2.5 dark:border-dream-border">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={allVisibleSelected ? onClearSelection : onSelectAllVisible}
            disabled={visibleServers.length === 0}
            className="inline-flex items-center gap-1.5 rounded-xl border border-pastel-blue/40 bg-white/80 px-2.5 py-1 text-xs font-bold text-gray-700 hover:bg-pastel-blue/15 disabled:opacity-40 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {allVisibleSelected ? <CheckSquare size={14} /> : <Square size={14} />}
            <span>{allVisibleSelected ? t('servers.deselect_all') : t('servers.select_all')}</span>
          </button>
          {selectedIds.size > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-pastel-blue/20 px-2.5 py-0.5 text-xs font-black text-blue-700 dark:bg-dream-neon-blue/20 dark:text-dream-neon-blue">
              <SquareCheck size={12} />
              {t('servers.selected_count', { count: selectedIds.size })}
            </span>
          )}
        </div>

        {selectedIds.size > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            {canBulkStart && (
              <button
                type="button"
                disabled={bulkBusy}
                onClick={() => setConfirmAction('start')}
                className="btn-puffy btn-puffy-green inline-flex items-center gap-1 px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50"
              >
                <Play size={13} /> {t('servers.bulk_start')}
              </button>
            )}
            {canBulkStop && (
              <button
                type="button"
                disabled={bulkBusy}
                onClick={() => setConfirmAction('stop')}
                className="btn-puffy btn-puffy-pink inline-flex items-center gap-1 px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50"
              >
                <Square size={13} /> {t('servers.bulk_stop')}
              </button>
            )}
            {canBulkRestart && (
              <button
                type="button"
                disabled={bulkBusy}
                onClick={() => setConfirmAction('restart')}
                className="btn-puffy inline-flex items-center gap-1 px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50"
              >
                <RotateCcw size={13} /> {t('servers.bulk_restart')}
              </button>
            )}
          </div>
        )}
      </div>

      <ConfirmActionModal
        open={Boolean(confirmAction)}
        tone={confirmAction === 'start' ? 'info' : 'warning'}
        title={confirmAction ? t(`servers.bulk_${confirmAction}`) : ''}
        description={
          confirmAction
            ? t('servers.bulk_confirm', {
                action: t(`server.action.${confirmAction}`),
                count: selectedIds.size,
              })
            : ''
        }
        confirmLabel={confirmAction ? t(`server.action.${confirmAction}`) : ''}
        loading={bulkBusy}
        onCancel={() => setConfirmAction(null)}
        onConfirm={async () => {
          if (!confirmAction) return
          const act = confirmAction
          setConfirmAction(null)
          await onBulkAction(act)
        }}
      />
    </div>
  )
}

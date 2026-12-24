'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search and filters above the notification list. The filters open on demand.
 * JA: お知らせの一覧の上に置く検索と絞り込み。絞り込みは必要なときだけ開く。
 */
import { useState } from 'react'
import { Search, SlidersHorizontal } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { translateKeySafe } from '@/lib/utils'

const NOTIFICATION_TYPES = [
  'backup', 'restore', 'automation', 'automation_confirmation', 'automation_skipped', 'server', 'server_group', 'server_auto_start', 'server_crash',
  'world_reset', 'file', 'transfer', 'alert', 'import', 'security', 'system_update', 'system_rollback',
] as const
const NOTIFICATION_STATUSES = ['running', 'cancelling', 'success', 'failed', 'cancelled'] as const

export interface NotificationFilterValue {
  type: string
  status: string
  server_id: string
  keyword: string
}

interface NotificationFiltersProps {
  value: NotificationFilterValue
  onChange: (value: NotificationFilterValue) => void
  servers: { id: string; name: string; display_name?: string }[]
}

export default function NotificationFilters({ value: filters, onChange, servers }: NotificationFiltersProps) {
  const { t } = useI18n()
  const [filtersOpen, setFiltersOpen] = useState(false)
  const filterCount = [filters.type, filters.status, filters.server_id].filter(Boolean).length
  const setFilter = (patch: Partial<NotificationFilterValue>) => onChange({ ...filters, ...patch })

  return (
    <div className="space-y-3">
      <div className="flex gap-2.5">
        <div className="relative min-w-0 flex-1">
          <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
          <input
            type="search"
            value={filters.keyword}
            onChange={(event) => setFilter({ keyword: event.target.value })}
            aria-label={t('notifications.search')}
            placeholder={t('notifications.search')}
            className={`${INPUT_CLASS} pl-11`}
          />
        </div>
        <button type="button" aria-expanded={filtersOpen} onClick={() => setFiltersOpen((open) => !open)} className="btn-plain inline-flex min-h-11 shrink-0 items-center gap-2 px-4 text-sm">
          <SlidersHorizontal size={17} aria-hidden="true" />
          {t('notifications.filters')}{filterCount > 0 && ` (${filterCount})`}
        </button>
      </div>
      {filtersOpen && (
        <div className="grid gap-2.5 sm:grid-cols-3">
          <select value={filters.type} onChange={(event) => setFilter({ type: event.target.value })} aria-label={t('notifications.filter_type')} className={INPUT_CLASS}>
            <option value="">{t('notifications.filter_all_types')}</option>
            {NOTIFICATION_TYPES.map((type) => <option key={type} value={type}>{translateKeySafe(t, `notifications.type_${type}`, type)}</option>)}
          </select>
          <select value={filters.status} onChange={(event) => setFilter({ status: event.target.value })} aria-label={t('notifications.filter_status')} className={INPUT_CLASS}>
            <option value="">{t('notifications.filter_all_status')}</option>
            {NOTIFICATION_STATUSES.map((status) => <option key={status} value={status}>{t(`notifications.status_${status}`)}</option>)}
          </select>
          <select value={filters.server_id} onChange={(event) => setFilter({ server_id: event.target.value })} aria-label={t('notifications.filter_server')} className={INPUT_CLASS}>
            <option value="">{t('notifications.filter_all_servers')}</option>
            {servers.map((server) => <option key={server.id} value={server.id}>{server.display_name || server.name}</option>)}
          </select>
        </div>
      )}
    </div>
  )
}

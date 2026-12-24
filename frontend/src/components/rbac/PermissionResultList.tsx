'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What someone can do in the end, and where each answer comes from.
 * JA: 最終的に何ができるかと、それがどこで決まっているかの一覧。
 */
import { useState } from 'react'
import { Check, Search, X } from 'lucide-react'
import { getPermissionLabel } from '@/components/rbac/permissionLabel'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

export interface PermissionResult {
  key: string
  description?: string
  allowed: boolean
  source: string
  /** EN: Number of servers it is limited to. JA: 対象が限られている場合の、サーバーの台数。 */
  serverCount?: number
}

export default function PermissionResultList({ results, className }: { results: PermissionResult[]; className?: string }) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [allowedOnly, setAllowedOnly] = useState(true)
  const words = query.trim().toLowerCase()
  const shown = results
    .map((item) => ({ ...item, label: getPermissionLabel(item.key, item.description, t) }))
    .filter((item) => (!allowedOnly || item.allowed || item.source.endsWith('deny')) && (!words || `${item.label} ${item.key}`.toLowerCase().includes(words)))

  return (
    <div className={cn('flex min-h-0 flex-col gap-3', className)}>
      <div className="relative shrink-0">
        <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
        <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={t('rbac.search_permissions')} placeholder={t('rbac.search_permissions')} className={cn(INPUT_CLASS, 'pl-10')} />
      </div>
      <label className="flex min-h-9 shrink-0 cursor-pointer items-center gap-3 text-sm font-bold text-gray-700 dark:text-gray-200">
        <input type="checkbox" checked={!allowedOnly} onChange={(event) => setAllowedOnly(!event.target.checked)} className="h-5 w-5 shrink-0 accent-blue-500" />
        {t('rbac.show_denied')}
      </label>
      <ul className="custom-scrollbar min-h-0 flex-1 space-y-1 overflow-y-auto">
        {shown.map((item) => (
          <li key={item.key} title={item.key} className="flex items-start gap-3 rounded-xl px-2 py-2 odd:bg-pastel-blue/10 dark:odd:bg-dream-bg/50">
            {item.allowed
              ? <Check size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-600 dark:text-dream-neon-green" />
              : <X size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-red-600 dark:text-red-300" />}
            <span className="min-w-0 flex-1 text-sm">
              <span className="block break-words font-bold text-gray-800 dark:text-white">{item.label}</span>
              <span className="block text-gray-600 dark:text-gray-300">
                {[t(item.allowed ? 'rbac.can' : 'rbac.cannot'), t(`rbac.source_${item.source}`), item.serverCount ? t('rbac.limited_servers', { count: item.serverCount }) : null].filter(Boolean).join(' / ')}
              </span>
            </span>
          </li>
        ))}
        {shown.length === 0 && <li className="py-6 text-center text-sm text-gray-600 dark:text-gray-300">{t('rbac.no_matching_permissions')}</li>}
      </ul>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Scrollable list for choosing any number of entries, such as roles or servers. Long lists can be searched.
 * JA: ロールやサーバーなどから、いくつでも選べる一覧。数が多い場合は検索できる。
 */
import { useState } from 'react'
import { Search } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

export interface CheckListItem {
  id: string
  label: string
  detail?: string
  disabled?: boolean
}

interface CheckListProps {
  label: string
  items: CheckListItem[]
  selected: ReadonlySet<string>
  onToggle: (id: string) => void
  emptyText: string
  disabled?: boolean
}

const SEARCH_FROM = 9

export default function CheckList({ label, items, selected, onToggle, emptyText, disabled = false }: CheckListProps) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const words = query.trim().toLowerCase()
  const shown = words ? items.filter((item) => `${item.label} ${item.detail ?? ''}`.toLowerCase().includes(words)) : items
  if (items.length === 0) return <p className="text-sm font-semibold text-gray-600 dark:text-gray-300">{emptyText}</p>

  return (
    <div className="space-y-2">
      {items.length >= SEARCH_FROM && (
        <div className="relative">
          <Search size={17} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
          <input value={query} onChange={(event) => setQuery(event.target.value)} aria-label={t('common.search')} placeholder={t('common.search')} className={cn(INPUT_CLASS, 'pl-10')} />
        </div>
      )}
      <ul aria-label={label} className="custom-scrollbar max-h-64 space-y-1 overflow-y-auto rounded-2xl border-2 border-pastel-blue/40 p-1.5 dark:border-dream-border">
        {shown.map((item) => {
          const locked = disabled || item.disabled
          return (
            <li key={item.id}>
              <label className={cn('flex min-h-11 items-center gap-3 rounded-xl px-3 py-1.5', locked ? 'cursor-not-allowed opacity-60' : 'cursor-pointer hover:bg-pastel-blue/15 dark:hover:bg-dream-border/40', selected.has(item.id) && 'bg-pastel-blue/20 dark:bg-dream-border/50')}>
                <input type="checkbox" checked={selected.has(item.id)} disabled={locked} onChange={() => onToggle(item.id)} className="h-5 w-5 shrink-0 accent-blue-500" />
                <span className="min-w-0 flex-1 break-words text-sm font-bold text-gray-800 dark:text-white">{item.label}</span>
                {item.detail && <span className="max-w-[45%] shrink-0 truncate text-sm text-gray-600 dark:text-gray-300">{item.detail}</span>}
              </label>
            </li>
          )
        })}
        {shown.length === 0 && <li className="px-3 py-4 text-center text-sm text-gray-600 dark:text-gray-300">{t('common.empty')}</li>}
      </ul>
    </div>
  )
}

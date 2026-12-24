'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Picks one entry from a long list, such as time zones, by typing part of its name.
 * JA: タイムゾーンのような長い一覧から、名前の一部を入力して 1 つを選ぶダイアログ。
 */
import { useMemo, useState, type ReactNode } from 'react'
import { Check, Search } from 'lucide-react'
import Dialog from '@/components/ui/Dialog'
import { INPUT_CLASS } from '@/components/ui/Field'
import { cn } from '@/lib/utils'

export interface SearchPickerItem {
  key: string
  label: string
  detail?: string
  /** EN: Extra words the search also matches. JA: 検索の対象に加える言葉。 */
  keywords?: string
  leading?: ReactNode
}

interface SearchPickerDialogProps {
  open: boolean
  onClose: () => void
  title: string
  placeholder: string
  hint?: string
  emptyText: string
  items: SearchPickerItem[]
  selected: string
  onSelect: (key: string) => void
  footer?: ReactNode
}

export default function SearchPickerDialog({ open, onClose, title, placeholder, hint, emptyText, items, selected, onSelect, footer }: SearchPickerDialogProps) {
  const [query, setQuery] = useState('')
  const filtered = useMemo(() => {
    const words = query.toLowerCase().trim()
    return words ? items.filter((item) => `${item.label} ${item.key} ${item.detail ?? ''} ${item.keywords ?? ''}`.toLowerCase().includes(words)) : items
  }, [items, query])
  const close = () => { setQuery(''); onClose() }

  return (
    <Dialog open={open} onClose={close} title={title} footer={footer} fill>
      <div className="relative shrink-0">
        <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
        <input type="search" autoFocus value={query} onChange={(event) => setQuery(event.target.value)} aria-label={placeholder} placeholder={placeholder} className={`${INPUT_CLASS} pl-11`} />
      </div>
      {hint && <p className="mt-1.5 shrink-0 text-sm text-gray-600 dark:text-gray-300">{hint}</p>}
      <ul className="custom-scrollbar mt-3 min-h-0 flex-1 space-y-1 overflow-y-auto overscroll-contain">
        {filtered.map((item) => {
          const active = item.key === selected
          return (
            <li key={item.key}>
              <button
                type="button"
                aria-pressed={active}
                onClick={() => { setQuery(''); onSelect(item.key) }}
                className={cn('flex min-h-12 w-full items-center gap-3 rounded-2xl px-3 py-2 text-left transition-colors', active ? 'bg-pastel-blue/40 dark:bg-dream-bg' : 'hover:bg-pastel-blue/15 dark:hover:bg-dream-bg/60')}
              >
                {item.leading}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-bold text-gray-800 dark:text-white">{item.label}</span>
                  {item.detail && <span className="block truncate text-xs text-gray-600 dark:text-gray-300">{item.detail}</span>}
                </span>
                {active && <Check size={18} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />}
              </button>
            </li>
          )
        })}
        {filtered.length === 0 && <li className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{emptyText}</li>}
      </ul>
    </Dialog>
  )
}

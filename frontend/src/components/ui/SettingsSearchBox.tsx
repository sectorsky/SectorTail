'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search box that lists matching settings and the place of each while typing.
 * JA: 入力に合う設定と、それぞれの場所を一覧で示す検索欄。
 */
import { useEffect, useId, useRef, useState } from 'react'
import { ChevronRight, Search } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { SearchableSetting } from '@/lib/settingsSearch'
import { cn } from '@/lib/utils'

interface Props<T extends SearchableSetting> {
  search: (query: string) => T[]
  placeOf: (entry: T) => string
  onChoose: (entry: T) => void
  /** EN: Example words that lead somewhere on this page. JA: その画面で見つかる言葉の例。 */
  placeholder: string
}

export default function SettingsSearchBox<T extends SearchableSetting>({ search, placeOf, onChoose, placeholder }: Props<T>) {
  const { t } = useI18n()
  const listId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState('')
  const [index, setIndex] = useState(0)
  const results = search(query)
  const open = query.trim() !== ''

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: PointerEvent) => { if (!rootRef.current?.contains(event.target as Node)) setQuery('') }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [open])

  const choose = (entry: T) => {
    setQuery('')
    onChoose(entry)
  }
  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') setQuery('')
    if (results.length === 0) return
    if (event.key === 'Enter') {
      event.preventDefault()
      choose(results[Math.min(index, results.length - 1)])
    }
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (!step) return
    event.preventDefault()
    setIndex((current) => (current + step + results.length) % results.length)
  }

  return (
    <div ref={rootRef} className="relative">
      <Search size={18} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
      <input
        type="search"
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={open && results[index] ? `${listId}-${results[index].id}` : undefined}
        value={query}
        onChange={(event) => { setQuery(event.target.value); setIndex(0) }}
        onKeyDown={onKeyDown}
        aria-label={t('server_settings.search_label')}
        placeholder={placeholder}
        className={cn(INPUT_CLASS, 'pl-10')}
      />
      {open && (
        <ul id={listId} role="listbox" aria-label={t('server_settings.search_label')} className="card-puffy absolute inset-x-0 top-full z-30 mt-2 max-h-[60dvh] overflow-y-auto rounded-3xl p-2">
          {results.length === 0 && <li className="px-3 py-4 text-sm font-medium text-gray-600 dark:text-gray-300">{t('server_settings.search_empty')}</li>}
          {results.map((entry, position) => (
            <li
              key={entry.id}
              id={`${listId}-${entry.id}`}
              role="option"
              aria-selected={position === index}
              onClick={() => choose(entry)}
              onPointerEnter={() => setIndex(position)}
              className={cn('flex min-h-12 cursor-pointer items-center gap-3 rounded-2xl px-3 py-1.5', position === index && 'bg-pastel-blue/25 dark:bg-dream-border/50')}
            >
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-bold text-gray-800 dark:text-white">{t(entry.labelKey)}</span>
                <span className="block text-xs text-gray-600 dark:text-gray-300">{placeOf(entry)}</span>
              </span>
              <ChevronRight size={17} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

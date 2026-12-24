'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Name field for adding a player, with names seen on this server offered while typing.
 * JA: プレイヤーを追加する入力欄。このサーバーに参加したことがある人の名前を候補として表示する。
 */
import { useId, useState, type ReactNode } from 'react'
import { Plus } from 'lucide-react'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

interface PlayerAddFormProps {
  label: string
  suggestions: string[]
  onAdd: (name: string) => Promise<void> | void
  /** EN: Extra field such as the operator level. JA: 権限のレベルなど、追加の入力欄。 */
  children?: ReactNode
}

export default function PlayerAddForm({ label, suggestions, onAdd, children }: PlayerAddFormProps) {
  const { t } = useI18n()
  const listId = useId()
  const [name, setName] = useState('')
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        const target = name.trim()
        if (target) void Promise.resolve(onAdd(target)).then(() => setName(''))
      }}
      className="flex flex-wrap gap-2.5"
    >
      <input value={name} onChange={(event) => setName(event.target.value)} list={listId} aria-label={t('players.player_placeholder')} placeholder={t('players.player_placeholder')} autoComplete="off" className={cn(INPUT_CLASS, 'w-auto min-w-0 flex-1 basis-48')} />
      <datalist id={listId}>{suggestions.map((item) => <option key={item} value={item} />)}</datalist>
      {children}
      <button type="submit" disabled={!name.trim()} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
        <Plus size={17} aria-hidden="true" /> {label}
      </button>
    </form>
  )
}

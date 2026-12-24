'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server tag manager providing inline creation, editing, and deletion of custom user tags.
 * JA: ユーザー定義タグのインライン追加、編集、および削除を提供するサーバータグ管理コンポーネント。
 */

import { Check, Pencil, Plus, Tag as TagIcon, Trash2, X } from 'lucide-react'
import { useState } from 'react'

import { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'
import { useServerTags } from './useServerTags'

interface Props {
  serverId: string
  /**
   * EN: Read-only auto-generated tags (server_type, status).
   * JA: 自動生成された表示専用タグ（server_type、ステータス等）。
   */
  autoTags?: string[]
}

export default function ServerTagManager({ serverId, autoTags = [] }: Props) {
  const { t } = useI18n()
  const { tags, loading, create, update, remove } = useServerTags(serverId)
  const [draft, setDraft] = useState('')
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingValue, setEditingValue] = useState('')

  const handleAdd = async () => {
    const v = draft.trim()
    if (!v) return
    const ok = await create(v)
    if (ok) setDraft('')
  }

  const handleStartEdit = (id: string, value: string) => {
    setEditingId(id)
    setEditingValue(value)
  }

  const handleConfirmEdit = async () => {
    if (!editingId) return
    const v = editingValue.trim()
    if (!v) {
      setEditingId(null)
      return
    }
    const ok = await update(editingId, v)
    if (ok) setEditingId(null)
  }

  const handleCancelEdit = () => {
    setEditingId(null)
    setEditingValue('')
  }

  const removeButton = 'flex h-9 w-9 items-center justify-center rounded-xl hover:bg-white/70 dark:hover:bg-dream-border'

  return (
    <SectionCard title={t('server_tags.title')} icon={TagIcon} description={t('server_tags.description')}>
      {loading ? <p className="text-sm text-gray-600 dark:text-gray-300">{t('common.loading')}</p> : tags.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {tags.map((tag) => (editingId === tag.id ? (
            <li key={tag.id} className="flex w-full items-center gap-2">
              <input
                autoFocus
                value={editingValue}
                onChange={(e) => setEditingValue(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') void handleConfirmEdit()
                  if (e.key === 'Escape') handleCancelEdit()
                }}
                aria-label={t('server_tags.edit_btn')}
                className={INPUT_CLASS}
              />
              <button type="button" aria-label={t('server_tags.confirm_edit')} onClick={() => void handleConfirmEdit()} className="btn-plain flex h-11 w-11 shrink-0 items-center justify-center"><Check size={17} aria-hidden="true" /></button>
              <button type="button" aria-label={t('server_tags.cancel_edit')} onClick={handleCancelEdit} className="btn-plain flex h-11 w-11 shrink-0 items-center justify-center"><X size={17} aria-hidden="true" /></button>
            </li>
          ) : (
            <li key={tag.id} className="flex items-center rounded-2xl bg-pastel-pink/35 pl-3.5 pr-1 text-sm font-bold text-gray-800 dark:bg-dream-neon-pink/20 dark:text-white">
              <span className="break-all py-2 pr-1">{tag.name}</span>
              <button type="button" aria-label={`${tag.name}: ${t('server_tags.edit_btn')}`} onClick={() => handleStartEdit(tag.id, tag.name)} className={removeButton}><Pencil size={15} aria-hidden="true" /></button>
              <button type="button" aria-label={`${tag.name}: ${t('server_tags.delete_btn')}`} onClick={() => void remove(tag.id)} className={removeButton}><Trash2 size={15} aria-hidden="true" /></button>
            </li>
          )))}
        </ul>
      )}
      <form onSubmit={(e) => { e.preventDefault(); void handleAdd() }} className="flex flex-wrap gap-2.5">
        <input value={draft} onChange={(e) => setDraft(e.target.value)} aria-label={t('server_tags.add_placeholder')} placeholder={t('server_tags.add_placeholder')} className={cn(INPUT_CLASS, 'w-auto min-w-0 flex-1 basis-40')} maxLength={64} />
        <button type="submit" disabled={!draft.trim()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50"><Plus size={17} aria-hidden="true" /> {t('server_tags.add_btn')}</button>
      </form>
      {autoTags.length > 0 && <p className="text-sm text-gray-600 dark:text-gray-300">{t('server_tags.auto_group')}: {autoTags.join(t('ui.list_separator'))}</p>}
    </SectionCard>
  )
}

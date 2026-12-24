'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saves the current server, period, and charts under a name so they can be opened again or shared.
 * JA: いまのサーバー・期間・グラフの組み合わせに名前を付けて保存し、あとから開いたり共有したりできるようにする。
 */
import { useEffect, useState } from 'react'
import { Globe, Pencil, Trash2, Users } from 'lucide-react'
import toast from 'react-hot-toast'
import SavedViewEditModal from '@/components/metrics/SavedViewEditModal'
import ActionMenu from '@/components/ui/ActionMenu'
import { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { viewsApi } from '@/lib/api'
import type { SavedView } from '@/types'

interface SavedViewsBarProps {
  currentConfig: () => Record<string, any>
  onApply: (cfg: Record<string, any>) => void
}

export default function SavedViewsBar({ currentConfig, onApply }: SavedViewsBarProps) {
  const { t } = useI18n()
  const [views, setViews] = useState<SavedView[]>([])
  const [editingView, setEditingView] = useState<SavedView | null>(null)
  const [name, setName] = useState('')
  const [shareAll, setShareAll] = useState(false)
  const [state, setState] = useState<'idle' | 'saving' | 'done' | 'error'>('idle')

  useEffect(() => {
    viewsApi.list().then(r => setViews(r.data)).catch(() => setViews([]))
  }, [])

  async function save() {
    if (!name.trim()) return
    setState('saving')
    try {
      const res = await viewsApi.create({
        name: name.trim(),
        config: currentConfig(),
        share_scope: shareAll ? 'all' : 'private',
      })
      setViews(prev => [...prev, res.data])
      setName('')
      setState('done')
    } catch {
      setState('error')
    }
  }

  async function remove(id: string) {
    try {
      await viewsApi.remove(id)
      setViews(prev => prev.filter(v => v.id !== id))
    } catch {
      toast.error(t('analytics.views_delete_failed'))
    }
  }

  return (
    <div className="space-y-3">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('analytics.views_title')}</h3>
      {views.length === 0 ? (
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('analytics.views_none')}</p>
      ) : (
        <ul className="divide-y divide-pastel-blue/25 rounded-2xl border border-pastel-blue/40 dark:divide-dream-border dark:border-dream-border">
          {views.map((view) => {
            const Scope = view.share_scope === 'all' ? Globe : view.share_scope === 'shared' ? Users : null
            return (
              <li key={view.id} className="flex items-center gap-2 py-1 pl-4 pr-1.5">
                <button type="button" onClick={() => onApply(view.config)} className="flex min-h-10 min-w-0 flex-1 items-center gap-2 text-left text-sm font-bold text-blue-700 hover:underline dark:text-dream-neon-blue">
                  <span className="min-w-0 break-words">{view.name}</span>
                  {Scope && <Scope size={15} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />}
                </button>
                <ActionMenu
                  className="border-transparent bg-transparent shadow-none"
                  items={[
                    { key: 'edit', label: t('analytics.views_edit'), icon: Pencil, onSelect: () => setEditingView(view) },
                    { key: 'delete', label: t('analytics.views_delete'), icon: Trash2, onSelect: () => void remove(view.id), danger: true },
                  ]}
                />
              </li>
            )
          })}
        </ul>
      )}
      <form className="space-y-2.5" onSubmit={(event) => { event.preventDefault(); void save() }}>
        <div className="flex gap-2.5">
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={128} aria-label={t('analytics.views_name_label')} placeholder={t('analytics.views_name_placeholder')} className={`${INPUT_CLASS} min-w-0 flex-1`} />
          <button type="submit" disabled={state === 'saving' || !name.trim()} className="btn-plain min-h-11 shrink-0 px-4 text-sm disabled:opacity-50">{t('analytics.views_save')}</button>
        </div>
        <label className="flex min-h-9 cursor-pointer items-center gap-2.5 text-sm text-gray-700 dark:text-gray-200">
          <input type="checkbox" checked={shareAll} onChange={(event) => setShareAll(event.target.checked)} className="h-5 w-5 accent-blue-500" />
          {t('analytics.views_share_all')}
        </label>
      </form>
      {(state === 'done' || state === 'error') && (
        <p role="status" className={state === 'done' ? 'text-sm font-bold text-green-700 dark:text-green-300' : 'text-sm font-bold text-red-600 dark:text-red-300'}>
          {t(state === 'done' ? 'analytics.views_saved' : 'analytics.views_save_failed')}
        </p>
      )}
      {editingView && (
        <SavedViewEditModal
          view={editingView}
          onClose={() => setEditingView(null)}
          onSaved={(updated) => setViews((current) => current.map((item) => (item.id === updated.id ? updated : item)))}
        />
      )}
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saved analytical views bar providing quick switching, sharing, and creation of dashboard presets.
 * JA: 分析ダッシュボードの表示設定（サーバー、期間、系列）を保存・共有・切替できるプリセットバー。
 */

import { useEffect, useState } from 'react'
import { Pencil } from 'lucide-react'
import { viewsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import type { SavedView } from '@/types'
import SavedViewEditModal from './SavedViewEditModal'

export default function SavedViewsBar({
  currentConfig,
  onApply,
}: {
  currentConfig: () => Record<string, any>
  onApply: (cfg: Record<string, any>) => void
}) {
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
    } catch { /* 権限不足等は静かに失敗 (バックエンドが強制) */ }
  }

  return (
    <div className="card-puffy p-4 space-y-3">
      <h3 className="font-bold text-sm text-gray-700 dark:text-white">{t('analytics.views_title')}</h3>
      <div className="flex flex-wrap gap-2 text-xs">
        {views.length === 0 && (
          <span className="text-gray-400 font-semibold">{t('analytics.views_none')}</span>
        )}
        {views.map(v => (
          <span key={v.id} className="inline-flex items-center gap-1 rounded-xl border-2 border-pastel-blue/40 bg-white pr-1.5 dark:border-dream-border dark:bg-dream-surface">
            <button onClick={() => onApply(v.config)}
              className="px-3 py-1.5 font-bold text-gray-600 dark:text-gray-200 inline-flex items-center gap-1.5">
              <span>{v.name}</span>
              {v.share_scope === 'all' && <YumekawaIcon name="globe" tone="blue" size={13} />}
              {v.share_scope === 'shared' && <YumekawaIcon name="users" tone="purple" size={13} />}
            </button>
            <button type="button" onClick={() => setEditingView(v)} aria-label={t('analytics.views_edit')}
              className="rounded-lg p-1 text-gray-400 hover:bg-pastel-blue/20 hover:text-gray-700 dark:hover:text-white">
              <Pencil size={12} />
            </button>
            {/* EN: Accessible delete action button. JA: プリセット削除操作ボタン。 */}
            <button type="button" onClick={() => remove(v.id)} aria-label={t('analytics.views_delete')}
              className="px-1 font-bold text-gray-300 hover:text-red-400">×</button>
          </span>
        ))}
        {editingView && (
          <SavedViewEditModal
            view={editingView}
            onClose={() => setEditingView(null)}
            onSaved={(updated) =>
              setViews((prev) => prev.map((item) => (item.id === updated.id ? updated : item)))
            }
          />
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <input value={name} onChange={e => setName(e.target.value)} maxLength={128}
          placeholder={t('analytics.views_name_placeholder')}
          className="px-2 py-1.5 rounded-lg border-2 border-pastel-blue/40 dark:bg-dream-surface dark:text-white font-bold" />
        <label className="flex items-center gap-1 font-semibold text-gray-500">
          <input type="checkbox" checked={shareAll} onChange={e => setShareAll(e.target.checked)} />
          {t('analytics.views_share_all')}
        </label>
        <button onClick={save} disabled={state === 'saving' || !name.trim()}
          className="px-4 py-1.5 rounded-xl bg-pastel-blue text-gray-700 font-bold shadow-btn disabled:opacity-50">
          {t('analytics.views_save')}
        </button>
      </div>
      {state === 'done' && <p role="status" className="text-xs text-green-600 font-semibold">{t('analytics.views_saved')}</p>}
      {state === 'error' && <p role="status" className="text-xs text-red-500 font-semibold">{t('analytics.views_save_failed')}</p>}
    </div>
  )
}

'use client'
/**
 * [第5回追加: 監査 Phase4 / 改修9] 保存済みビューバー。
 *
 * 分析画面の表示状態 (サーバー / 期間 / 系列 / タイムゾーン / 粒度) を
 * 名前付きで保存・復元する。共有 (全ユーザー) はバックエンドが
 * metrics.view.share 権限と config 内サーバー権限を検証する。
 */
import { useEffect, useState } from 'react'
import { viewsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import type { SavedView } from '@/types'

export default function SavedViewsBar({
  currentConfig,
  onApply,
}: {
  currentConfig: () => Record<string, any>
  onApply: (cfg: Record<string, any>) => void
}) {
  const { t } = useI18n()
  const [views, setViews] = useState<SavedView[]>([])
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
          <span key={v.id} className="inline-flex items-center gap-1">
            <button onClick={() => onApply(v.config)}
              className="px-3 py-1.5 rounded-xl bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-200 font-bold border-2 border-pastel-blue/40">
              {v.name}{v.share_scope === 'all' ? ' 🌐' : ''}
            </button>
            {/* [TSK-07] aria-label は結果通知 (views_deleted) ではなく
                操作名キー (views_delete) を使用する */}
            <button onClick={() => remove(v.id)} aria-label={t('analytics.views_delete')}
              className="text-gray-300 hover:text-red-400 font-bold">×</button>
          </span>
        ))}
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

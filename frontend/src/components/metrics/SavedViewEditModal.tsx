'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Yumekawa modal for renaming a saved analytics view and configuring its share scope and target users.
 * JA: 保存済み分析ビューの名前変更および共有範囲・共有対象ユーザー設定を行うゆめかわモーダル。
 */

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import toast from 'react-hot-toast'
import { userApi, viewsApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import type { SavedView } from '@/types'

interface Props {
  view: SavedView
  onClose: () => void
  onSaved: (updated: SavedView) => void
}

interface UserSummary {
  id: string
  username: string
  display_name?: string
}

export default function SavedViewEditModal({ view, onClose, onSaved }: Props) {
  const { t } = useI18n()
  const [name, setName] = useState(view.name)
  const initialScope: 'private' | 'shared' | 'all' =
    view.share_scope === 'all' || view.share_scope === 'shared' ? view.share_scope : 'private'
  const [shareScope, setShareScope] = useState<'private' | 'shared' | 'all'>(initialScope)
  const [sharedUserIds, setSharedUserIds] = useState<string[]>(view.shared_user_ids || [])
  const [users, setUsers] = useState<UserSummary[]>([])
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (shareScope !== 'shared' || users.length > 0) return
    userApi.list({ limit: 200 })
      .then((res) => setUsers(Array.isArray(res.data) ? res.data : (res.data?.users ?? [])))
      .catch(() => setUsers([]))
  }, [shareScope, users.length])

  function toggleUser(uid: string) {
    setSharedUserIds((prev) =>
      prev.includes(uid) ? prev.filter((id) => id !== uid) : [...prev, uid],
    )
  }

  async function handleSave() {
    const trimmed = name.trim()
    if (!trimmed) return
    setSaving(true)
    try {
      const res = await viewsApi.update(view.id, {
        name: trimmed,
        share_scope: shareScope,
        shared_user_ids: shareScope === 'shared' ? sharedUserIds : [],
      })
      toast.success(t('analytics.views_updated'))
      const updatedView: SavedView =
        res?.data && res.data.id
          ? res.data
          : {
              ...view,
              name: trimmed,
              share_scope: shareScope,
              shared_user_ids: shareScope === 'shared' ? sharedUserIds : [],
            }
      onSaved(updatedView)
      onClose()
    } catch {
      toast.error(t('analytics.views_update_failed'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md space-y-4 p-6"
      >
        <div className="flex items-center justify-between">
          <h3 className="text-base font-black text-gray-800 dark:text-white">
            {t('analytics.views_edit_title')}
          </h3>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
          >
            <X size={16} />
          </button>
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('analytics.views_name_label')}
          </label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={60}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('analytics.views_share_scope')}
          </label>
          <select
            value={shareScope}
            onChange={(e) => setShareScope(e.target.value as 'private' | 'shared' | 'all')}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-bold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            <option value="private">{t('analytics.views_scope_private')}</option>
            <option value="shared">{t('analytics.views_scope_shared')}</option>
            <option value="all">{t('analytics.views_scope_all')}</option>
          </select>
        </div>

        {shareScope === 'shared' && (
          <div className="space-y-1.5">
            <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('analytics.views_shared_users')}
            </label>
            <div className="max-h-36 space-y-1 overflow-y-auto rounded-2xl border-2 border-pastel-blue/30 bg-white/70 p-2 dark:border-dream-border dark:bg-dream-bg">
              {users.length === 0 ? (
                <p className="py-2 text-center text-xs text-gray-400">{t('common.loading')}</p>
              ) : (
                users.map((u) => (
                  <label
                    key={u.id}
                    className="flex cursor-pointer items-center gap-2 rounded-xl px-2 py-1 text-xs font-semibold text-gray-700 hover:bg-pastel-blue/15 dark:text-gray-200 dark:hover:bg-dream-surface"
                  >
                    <input
                      type="checkbox"
                      checked={sharedUserIds.includes(u.id)}
                      onChange={() => toggleUser(u.id)}
                    />
                    <span className="truncate">{u.display_name || u.username}</span>
                  </label>
                ))
              )}
            </div>
          </div>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            disabled={saving || !name.trim()}
            onClick={handleSave}
            className="btn-puffy px-5 py-2 text-xs font-bold text-gray-800 disabled:opacity-40"
          >
            {t('common.save')}
          </button>
        </div>
      </motion.div>
    </div>
  )
}

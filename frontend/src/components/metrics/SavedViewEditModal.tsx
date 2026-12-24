'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Renames a saved view and decides who else can open it.
 * JA: 保存した表示の名前と、ほかにだれが開けるかを変更する。
 */
import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { userApi, viewsApi } from '@/lib/api'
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
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t('analytics.views_edit_title')}
      footer={
        <button type="button" disabled={saving || !name.trim()} onClick={() => void handleSave()} className="btn-puffy ml-auto min-h-11 min-w-32 px-6 text-sm disabled:opacity-50">
          {saving ? t('common.saving') : t('common.save')}
        </button>
      }
    >
      <div className="space-y-4">
        <Field label={t('analytics.views_name_label')}>
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={60} className={INPUT_CLASS} />
        </Field>
        <Field label={t('analytics.views_share_scope')}>
          <select value={shareScope} onChange={(event) => setShareScope(event.target.value as 'private' | 'shared' | 'all')} className={INPUT_CLASS}>
            <option value="private">{t('analytics.views_scope_private')}</option>
            <option value="shared">{t('analytics.views_scope_shared')}</option>
            <option value="all">{t('analytics.views_scope_all')}</option>
          </select>
        </Field>
        {shareScope === 'shared' && (
          <fieldset>
            <legend className="mb-1.5 text-sm font-bold text-gray-700 dark:text-gray-100">{t('analytics.views_shared_users')}</legend>
            <div className="custom-scrollbar max-h-48 overflow-y-auto rounded-2xl border border-pastel-blue/40 p-2 dark:border-dream-border">
              {users.length === 0 ? (
                <p className="py-2 text-center text-sm text-gray-600 dark:text-gray-300">{t('common.loading')}</p>
              ) : users.map((user) => (
                <label key={user.id} className="flex min-h-10 cursor-pointer items-center gap-3 rounded-xl px-2 text-sm text-gray-800 hover:bg-pastel-blue/15 dark:text-gray-100 dark:hover:bg-dream-bg/60">
                  <input type="checkbox" checked={sharedUserIds.includes(user.id)} onChange={() => toggleUser(user.id)} className="h-5 w-5 shrink-0 accent-blue-500" />
                  <span className="min-w-0 truncate">{user.display_name || user.username}</span>
                </label>
              ))}
            </div>
          </fieldset>
        )}
      </div>
    </Dialog>
  )
}

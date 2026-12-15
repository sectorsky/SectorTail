'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server deletion Danger Zone card guarded by server.delete permission and name confirmation.
 * JA: server.delete 権限とサーバー名一致確認を伴う危険ゾーン（削除）カードコンポーネント。
 */

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { MinecraftServer } from '@/types'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'

interface Props {
  server: MinecraftServer
  canDeleteServer: boolean
}

export default function ServerDangerZoneCard({ server, canDeleteServer }: Props) {
  const { t } = useI18n()
  const router = useRouter()
  const [showDelete, setShowDelete] = useState(false)
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)

  const handleDelete = async () => {
    if (deleteConfirm !== server.name) {
      toast.error(t('server_settings.danger_confirm_error', { name: server.name }))
      return
    }
    setDeleting(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      toast.success(t('server_settings.danger_delete_success'))
      router.push('/servers')
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(t('server_settings.danger_delete_error'))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="card-puffy p-6 border-2 border-red-200 dark:border-red-900 space-y-4">
      <h2 className="font-black text-red-500 text-xl flex items-center gap-2">
        <Trash2 size={20} /> {t('server_settings.danger_title')}
      </h2>

      {!canDeleteServer ? (
        <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
          {t('server_settings.permission_delete_required')}
        </p>
      ) : !showDelete ? (
        <button
          type="button"
          onClick={() => setShowDelete(true)}
          className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl"
        >
          {t('server_settings.danger_delete_btn')}
        </button>
      ) : (
        <div className="space-y-4">
          <p className="flex items-center gap-2 text-sm text-red-500 font-semibold"><YumekawaIcon name="warning" tone="danger" size={16} />{t('server_settings.danger_warning')}</p>
          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="delete-files"
              checked={deleteFiles}
              onChange={(e) => setDeleteFiles(e.target.checked)}
              className="w-4 h-4 accent-red-400 cursor-pointer"
            />
            <label htmlFor="delete-files" className="text-sm font-bold text-red-500 cursor-pointer">
              {t('server_settings.danger_delete_files')}
            </label>
          </div>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
              {t('server_settings.danger_confirm_label', { name: server.name })}
            </label>
            <input
              value={deleteConfirm}
              onChange={(e) => setDeleteConfirm(e.target.value)}
              placeholder={server.name}
              className="w-full px-4 py-2.5 rounded-2xl border-2 border-red-300 dark:border-red-800 dark:bg-dream-surface dark:text-white focus:outline-none focus:border-red-500 bg-white"
            />
          </div>
          <div className="flex gap-3 flex-wrap">
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleteConfirm !== server.name || deleting}
              className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl disabled:opacity-50"
            >
              {t('server_settings.danger_execute')}
            </button>
            <button
              type="button"
              onClick={() => {
                setShowDelete(false)
                setDeleteConfirm('')
              }}
              className="px-6 py-3 rounded-2xl border-2 border-gray-300 dark:border-dream-border text-gray-600 dark:text-gray-300 font-bold hover:bg-gray-50 dark:hover:bg-dream-surface transition"
            >
              {t('server_settings.danger_cancel')}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

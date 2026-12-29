'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modal for deleting a Minecraft server instance with optional disk cleanup.
 * JA: サーバーデータの完全削除オプション付きで Minecraft サーバーの削除を確認するモーダル。
 */

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Trash2, X } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { isReauthCancelled } from '@/lib/reauth'
import { deleteServer } from '@/lib/serverDeletion'
import { MinecraftServer } from '@/types'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

interface ServerDeleteModalProps {
  server: MinecraftServer
  onClose: () => void
  onDeleted: () => void
}

/**
 * EN: Renders the server delete confirmation dialog requiring name confirmation when deleting files on disk.
 * JA: ディスク上ファイル完全削除時にサーバー名の一致入力を必須とするサーバー削除確認モーダルを描画する。
 */
export default function ServerDeleteModal({
  server,
  onClose,
  onDeleted,
}: ServerDeleteModalProps) {
  const { t } = useI18n()
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [confirmName, setConfirmName] = useState('')
  const [loading, setLoading] = useState(false)
  const [externalOnly, setExternalOnly] = useState(0)

  useEffect(() => {
    let active = true
    backupApi.connections(server.id)
      .then(({ data }) => { if (active) setExternalOnly(data?.external_only_count ?? 0) })
      .catch((error) => logger.debug('[server_delete] backup count unavailable', error))
    return () => { active = false }
  }, [server.id])

  const targetName = server.display_name || server.name
  const requiresTypedName = deleteFiles
  const canSubmit = !loading && (!requiresTypedName || confirmName.trim() === targetName)

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !loading) onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [loading, onClose])

  const handleDelete = async () => {
    if (!canSubmit) return
    setLoading(true)
    try {
      const result = await deleteServer(server.id, deleteFiles)
      if (result === 'unconfirmed') toast.error(t('servers.delete_unconfirmed'))
      else toast.success(t(result === 'removing' ? 'servers.delete_success_removing' : 'servers.delete_success', { name: targetName }))
      onDeleted()
      onClose()
    } catch (e: any) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, t('servers.delete_error'), t))
    } finally {
      setLoading(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => { if (e.target === e.currentTarget && !loading) onClose() }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md p-6 sm:p-8 space-y-5"
        role="dialog"
        aria-modal="true"
        aria-labelledby="server-delete-modal-title"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-3 rounded-2xl bg-red-100 dark:bg-red-900/30 shrink-0">
              <Trash2 size={22} className="text-red-500" />
            </div>
            <div className="min-w-0">
              <h2 id="server-delete-modal-title" className="text-xl font-extrabold text-gray-800 dark:text-white">
                {t('servers.delete_modal_title')}
              </h2>
              <p className="text-sm font-bold text-gray-500 dark:text-gray-300 truncate">{targetName}</p>
            </div>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            aria-label={t('common.cancel')}
            className="rounded-xl p-1.5 text-gray-400 hover:bg-pastel-blue/15 hover:text-gray-600 dark:hover:bg-dream-surface dark:hover:text-gray-200 disabled:opacity-40"
          >
            <X size={18} />
          </button>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('servers.delete_confirm')}</p>
        {externalOnly > 0 && (
          <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-bold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
            {t('backup.server_delete_external', { count: externalOnly })}
          </p>
        )}
        <label className="flex items-start gap-3 p-3 rounded-2xl bg-red-50 dark:bg-red-900/20 cursor-pointer border border-red-200 dark:border-red-800">
          <input
            type="checkbox"
            checked={deleteFiles}
            disabled={loading}
            onChange={(e) => {
              const checked = e.target.checked
              setDeleteFiles(checked)
              if (!checked) setConfirmName('')
            }}
            className="mt-0.5 w-4 h-4 rounded accent-red-500"
          />
          <div>
            <span className="text-sm font-bold text-red-600 dark:text-red-400">
              {t('servers.delete_files')}
            </span>
            <p className="text-xs text-red-500 dark:text-red-300 mt-0.5">{t('servers.delete_files_desc')}</p>
          </div>
        </label>
        {requiresTypedName && (
          <div className="space-y-1.5">
            <label className="block text-xs font-bold text-red-600 dark:text-red-300">
              {t('servers.delete_type_name_prompt', { name: targetName })}
            </label>
            <input
              type="text"
              value={confirmName}
              disabled={loading}
              onChange={(e) => setConfirmName(e.target.value)}
              placeholder={targetName}
              className="w-full rounded-2xl border-2 border-red-300/70 dark:border-red-700/60 bg-white dark:bg-well px-3.5 py-2 text-sm font-bold text-gray-800 dark:text-white focus:outline-none focus:border-red-400"
            />
          </div>
        )}
        <div className="flex gap-3">
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
          >
            {t('common.cancel')}
          </button>
          <motion.button
            type="button"
            whileHover={{ scale: canSubmit ? 1.02 : 1 }}
            whileTap={{ scale: canSubmit ? 0.98 : 1 }}
            onClick={() => void handleDelete()}
            disabled={!canSubmit}
            className="flex-1 py-2.5 btn-puffy btn-puffy-danger font-bold disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2"
          >
            {loading && <LoadingSpinner size="sm" hideText />}
            <span>{loading ? t('common.deleting') : t('servers.delete_btn')}</span>
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

'use client'

/**
 * EN: Confirmation modal for deleting a Minecraft server instance with optional disk cleanup.
 * JA: サーバーデータの完全削除オプション付きで Minecraft サーバーの削除を確認するモーダル。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import { serverApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'

interface ServerDeleteModalProps {
  server: MinecraftServer
  onClose: () => void
  onDeleted: () => void
}

/**
 * EN: Renders the server delete confirmation dialog matching the shared puffy modal motion pattern.
 * JA: 共通のパフィーモーダルモーション仕様に沿ってサーバー削除確認ダイアログを描画する。
 */
export default function ServerDeleteModal({
  server,
  onClose,
  onDeleted,
}: ServerDeleteModalProps) {
  const { t } = useI18n()
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [loading, setLoading] = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      toast.success(t('servers.delete_success', { name: server.display_name }))
      onDeleted()
      onClose()
    } catch (e: any) {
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
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md p-8 space-y-5"
      >
        <div className="flex items-center gap-3">
          <div className="p-3 rounded-2xl bg-red-100 dark:bg-red-900/30">
            <Trash2 size={22} className="text-red-500" />
          </div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">
              {t('servers.delete_modal_title')}
            </h2>
            <p className="text-sm text-gray-400">「{server.display_name}」</p>
          </div>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('servers.delete_confirm')}</p>
        <label className="flex items-start gap-3 p-3 rounded-2xl bg-red-50 dark:bg-red-900/20 cursor-pointer border border-red-200 dark:border-red-800">
          <input
            type="checkbox"
            checked={deleteFiles}
            onChange={(e) => setDeleteFiles(e.target.checked)}
            className="mt-0.5 w-4 h-4 rounded accent-red-500"
          />
          <div>
            <span className="text-sm font-bold text-red-600 dark:text-red-400">
              {t('servers.delete_files')}
            </span>
            <p className="text-xs text-red-400 mt-0.5">{t('servers.delete_files_desc')}</p>
          </div>
        </label>
        <div className="flex gap-3">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors"
          >
            {t('common.cancel')}
          </button>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleDelete}
            disabled={loading}
            className="flex-1 py-2.5 btn-puffy btn-puffy-danger text-white font-bold disabled:opacity-50"
          >
            {loading ? t('common.deleting') : t('servers.delete_btn')}
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

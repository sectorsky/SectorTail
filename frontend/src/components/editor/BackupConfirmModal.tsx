'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modal asking whether to create a backup file before saving modifications.
 * JA: ファイル保存前にバックアップコピーを作成するか確認するモーダルダイアログ。
 */
import { motion } from 'framer-motion'
import { Archive, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for BackupConfirmModal component.
 * JA: BackupConfirmModal コンポーネントのプロパティ定義。
 */
interface Props {
  path: string
  onConfirm: () => void
  onSkip: () => void
  onClose: () => void
}

export default function BackupConfirmModal({ path, onConfirm, onSkip, onClose }: Props) {
  const { t } = useI18n()

  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-md p-6 relative"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400">
          <X size={18} />
        </button>
        
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 rounded-2xl bg-pastel-blue/20 flex items-center justify-center text-blue-500">
            <Archive size={24} />
          </div>
          <div>
            <h2 className="text-lg font-black text-gray-800 dark:text-white">{t('editor.backup_confirm_title')}</h2>
            <p className="text-xs text-gray-500 font-mono truncate max-w-[200px]">{path}</p>
          </div>
        </div>

        <p className="text-sm text-gray-600 dark:text-gray-300 mb-6">
          {t('editor.backup_confirm_desc')}
        </p>

        <div className="flex gap-3">
          <button onClick={onSkip} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50 transition-colors">
            {t('editor.backup_skip')}
          </button>
          <button onClick={onConfirm} className="flex-1 btn-puffy py-2.5 text-gray-700 font-bold">
            {t('editor.backup_create')}
          </button>
        </div>
      </motion.div>
    </motion.div>
  )
}

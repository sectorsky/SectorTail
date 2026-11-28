'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal confirming whether to save or discard unsaved changes before closing files or exiting.
 * JA: ファイルを閉じる、またはエディタを終了する前に未保存の変更を保存するか破棄するかを確認するモーダル。
 */
import { motion } from 'framer-motion'
import { AlertTriangle, X, Save, Trash2 } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for UnsavedConfirmModal component.
 * JA: UnsavedConfirmModal コンポーネントのプロパティ定義。
 */
interface Props {
  fileName?: string | null
  onSaveAndClose?: () => void
  onCloseWithoutSaving: () => void
  onCancel: () => void
}

export default function UnsavedConfirmModal({ fileName, onSaveAndClose, onCloseWithoutSaving, onCancel }: Props) {
  const { t } = useI18n()
  const isExitAll = !fileName

  return (
    <motion.div
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onCancel()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-md p-6 relative"
      >
        <button onClick={onCancel} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 transition-colors">
          <X size={18} />
        </button>

        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 rounded-2xl bg-orange-100 dark:bg-orange-900/30 flex items-center justify-center text-orange-500 shadow-sm">
            <AlertTriangle size={24} />
          </div>
          <div>
            <h2 className="text-lg font-black text-gray-800 dark:text-white">{t('editor.unsaved_confirm_title')}</h2>
          </div>
        </div>

        <p className="text-sm text-gray-600 dark:text-gray-300 mb-6 leading-relaxed">
          {isExitAll
            ? t('editor.unsaved_all_confirm_desc')
            : t('editor.unsaved_confirm_desc', { name: fileName! })
          }
        </p>

        <div className="flex flex-col sm:flex-row gap-3">
          <button onClick={onCancel} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border text-gray-500 dark:text-gray-400 font-bold hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors">
            {t('common.cancel')}
          </button>
          <button onClick={onCloseWithoutSaving} className="flex-1 py-2.5 rounded-2xl bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 font-bold hover:bg-red-200 dark:hover:bg-red-900/50 transition-colors flex items-center justify-center gap-2">
            <Trash2 size={16} />
            {isExitAll ? t('editor.exit_editor') : t('editor.close_without_saving')}
          </button>
          {onSaveAndClose && (
            <button onClick={onSaveAndClose} className="flex-1 btn-puffy py-2.5 text-gray-700 font-bold flex items-center justify-center gap-2">
              <Save size={16} />
              {t('editor.save_and_close')}
            </button>
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}

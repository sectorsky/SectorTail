'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modal dialog displayed before overwriting existing world data with an uploaded ZIP archive.
 * JA: アップロードされた ZIP アーカイブで既存ワールドデータを上書きインポートする前の確認モーダルダイアログ。
 */

import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, AlertTriangle, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  isOpen: boolean
  filename: string
  onClose: () => void
  onConfirm: () => void
  loading: boolean
}

export default function WorldImportConfirmModal({
  isOpen,
  filename,
  onClose,
  onConfirm,
  loading,
}: Props) {
  const { t } = useI18n()

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20 }}
            transition={{ type: 'spring', damping: 26, stiffness: 300 }}
            className="card-puffy max-w-md w-full p-6 space-y-4 relative bg-white dark:bg-dream-surface border-2 border-pastel-pink/40 shadow-xl"
          >
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              aria-label={t('common.cancel')}
              className="absolute top-4 right-4 p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400 hover:text-gray-600 dark:hover:text-white disabled:opacity-40"
            >
              <X size={18} />
            </button>

            <div className="flex items-center gap-3 text-pastel-pink">
              <div className="p-2.5 rounded-2xl bg-pastel-pink/15">
                <AlertTriangle size={24} />
              </div>
              <h3 className="text-lg font-black text-gray-800 dark:text-white">
                {t('world_manager.import_confirm_title')}
              </h3>
            </div>

            <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
              {t('world_manager.import_confirm_body', { filename })}
            </p>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                disabled={loading}
                className="px-4 py-2 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-bg transition disabled:opacity-40"
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                onClick={onConfirm}
                disabled={loading}
                className="btn-puffy px-4 py-2 text-xs font-bold bg-pastel-pink text-white hover:brightness-105 disabled:opacity-50 flex items-center gap-1.5"
              >
                <Upload size={13} />
                {loading ? t('world_manager.importing') : t('world_manager.import_confirm_submit')}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

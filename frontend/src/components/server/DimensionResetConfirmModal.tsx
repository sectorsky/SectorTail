'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modal dialog for resetting Minecraft dimensions (Overworld, Nether, End).
 * JA: Minecraftディメンション（オーバーワールド、ネザー、エンド）リセット確認モーダルダイアログ。
 */

import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { AlertTriangle, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  isOpen: boolean
  dimensionName: string
  onClose: () => void
  onConfirm: () => void
  loading: boolean
}

export default function DimensionResetConfirmModal({
  isOpen,
  dimensionName,
  onClose,
  onConfirm,
  loading,
}: Props) {
  const { t } = useI18n()

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 15 }}
          transition={{ type: 'spring', damping: 26, stiffness: 310 }}
          className="card-puffy max-w-md w-full p-6 space-y-4 relative bg-white dark:bg-dream-surface border-2 border-pastel-pink/40 shadow-xl"
        >
          <button
            type="button"
            onClick={onClose}
            className="absolute top-4 right-4 p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400 hover:text-gray-600 dark:hover:text-white"
          >
            <X size={18} />
          </button>

          <div className="flex items-center gap-3 text-pastel-pink">
            <div className="p-2.5 rounded-2xl bg-pastel-pink/15">
              <AlertTriangle size={24} />
            </div>
            <h3 className="text-lg font-black text-gray-800 dark:text-white">
              {t('world_manager.reset_confirm_title', { dimension: dimensionName })}
            </h3>
          </div>

          <p className="text-xs text-gray-600 dark:text-gray-300 leading-relaxed">
            {t('world_manager.reset_confirm_desc', { dimension: dimensionName })}
          </p>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className="px-4 py-2 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-dream-surface transition"
            >
              {t('world_manager.cancel')}
            </button>
            <button
              type="button"
              onClick={onConfirm}
              disabled={loading}
              className="btn-puffy px-4 py-2 text-xs font-bold bg-pastel-pink text-white hover:brightness-105 disabled:opacity-50"
            >
              {loading ? t('world_manager.reset_executing') : t('world_manager.execute_reset')}
            </button>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}

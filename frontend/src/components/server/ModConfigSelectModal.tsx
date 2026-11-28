'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog prompting user to select a target configuration file when multiple matches exist.
 * JA: 複数の設定ファイル候補が存在する場合に対象ファイルを選択させるモーダルダイアログ。
 */

import React from 'react'
import { motion } from 'framer-motion'
import { FileCode, X, ChevronRight } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface ModConfigSelectModalProps {
  filename: string
  candidates: string[]
  onSelect: (path: string) => void
  onClose: () => void
}

export default function ModConfigSelectModal({
  filename,
  candidates,
  onSelect,
  onClose,
}: ModConfigSelectModalProps) {
  const { t } = useI18n()

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-lg bg-white dark:bg-dream-surface overflow-hidden flex flex-col max-h-[85vh]"
      >
        <div className="flex items-center justify-between p-4 border-b border-pastel-blue/20 dark:border-dream-border">
          <div className="flex items-center gap-2 min-w-0">
            <div className="p-2 rounded-xl bg-pastel-blue/20 text-blue-600 dark:bg-dream-surface dark:text-dream-neon-blue">
              <FileCode size={20} />
            </div>
            <div className="min-w-0">
              <h3 className="font-black text-gray-800 dark:text-gray-100 text-base truncate">
                {t('api.mods.select_config_title')}
              </h3>
              <p className="text-xs text-gray-500 dark:text-gray-400 truncate">
                {filename}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-gray-100 dark:hover:bg-white/5 transition-colors text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-4 space-y-3 overflow-y-auto flex-1">
          <p className="text-xs text-gray-600 dark:text-gray-300">
            {t('api.mods.select_config_desc')}
          </p>

          <div className="space-y-2">
            {candidates.map((path) => (
              <button
                key={path}
                type="button"
                onClick={() => onSelect(path)}
                className="w-full text-left p-3 rounded-xl border border-pastel-blue/20 dark:border-dream-border hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/80 transition-all flex items-center justify-between group"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <FileCode size={16} className="text-blue-600 dark:text-dream-neon-blue flex-shrink-0" />
                  <span className="font-mono text-xs font-bold text-gray-800 dark:text-gray-200 truncate">
                    {path}
                  </span>
                </div>
                <ChevronRight size={16} className="text-gray-400 group-hover:translate-x-0.5 transition-transform flex-shrink-0" />
              </button>
            ))}
          </div>
        </div>

        <div className="p-3 bg-gray-50 dark:bg-black/20 border-t border-pastel-blue/20 dark:border-dream-border flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 text-xs font-bold text-gray-500 hover:bg-gray-200 dark:hover:bg-white/5 rounded-xl transition-colors"
          >
            {t('common.cancel')}
          </button>
        </div>
      </motion.div>
    </div>
  )
}

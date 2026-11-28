'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server restart reminder banner displayed when mods or plugins have been modified.
 * JA: MOD やプラグインが変更された際にサーバー再起動を促す通知バナーコンポーネント。
 */

import React from 'react'
import { motion } from 'framer-motion'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'

interface ModRestartBannerProps {
  onRestart: () => void
  restarting: boolean
}

export default function ModRestartBanner({ onRestart, restarting }: ModRestartBannerProps) {
  const { t } = useI18n()

  return (
    <motion.div
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      className="card-puffy p-4 bg-pastel-yellow/30 dark:bg-dream-surface border border-pastel-yellow dark:border-dream-border flex flex-col sm:flex-row items-center justify-between gap-3"
    >
      <div className="flex items-center gap-3">
        <div className="p-2 rounded-2xl bg-pastel-yellow/50 text-amber-700 dark:bg-dream-surface dark:text-dream-neon-yellow flex-shrink-0">
          <AlertTriangle size={20} />
        </div>
        <p className="font-bold text-sm text-gray-800 dark:text-gray-100">
          {t('api.mods.restart_required_banner')}
        </p>
      </div>
      <button
        type="button"
        onClick={onRestart}
        disabled={restarting}
        className="btn-puffy btn-puffy-pink px-4 py-2 text-gray-800 dark:text-gray-900 font-black text-xs flex items-center gap-2 transition-opacity disabled:opacity-50 whitespace-nowrap flex-shrink-0"
      >
        {restarting ? (
          <LoadingSpinner size="sm" hideText className="py-0" />
        ) : (
          <RotateCcw size={14} />
        )}
        <span>{t('api.mods.restart_now_btn')}</span>
      </button>
    </motion.div>
  )
}

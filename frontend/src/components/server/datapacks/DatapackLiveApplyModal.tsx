'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Prompt modal offering live console command execution or next-restart application after datapack changes.
 * JA: データパック変更後に稼働中コンソールへのライブ適用または次回再起動時の適用を選択するモーダル。
 */

import React from 'react'
import { motion } from 'framer-motion'
import { Terminal, RotateCw, X } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import type { LiveApplyPrompt } from '@/hooks/useServerDatapacks'

interface DatapackLiveApplyModalProps {
  prompt: LiveApplyPrompt | null
  loading: boolean
  onApplyNow: () => void
  onDefer: () => void
}

export default function DatapackLiveApplyModal({
  prompt,
  loading,
  onApplyNow,
  onDefer,
}: DatapackLiveApplyModalProps) {
  const { t } = useI18n()
  if (!prompt) return null

  const commandPreview =
    prompt.action === 'reload'
      ? 'reload'
      : `datapack ${prompt.action} "file/${prompt.name || ''}"`

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="card-puffy w-full max-w-md space-y-4 p-6"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="rounded-xl bg-pastel-green/40 p-2 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green">
              <Terminal size={20} />
            </div>
            <h3 className="text-lg font-black text-gray-800 dark:text-white">
              {t('datapacks.live_modal_title')}
            </h3>
          </div>
          <button
            type="button"
            onClick={onDefer}
            disabled={loading}
            className="rounded-xl p-1 text-gray-400 hover:text-gray-600 disabled:opacity-50 dark:hover:text-gray-200"
            aria-label={t('common.close')}
          >
            <X size={18} />
          </button>
        </div>

        <p className="text-sm font-bold text-gray-600 dark:text-gray-300">
          {t('datapacks.live_modal_desc')}
        </p>

        <div className="rounded-xl border border-pastel-blue/30 bg-pastel-blue/10 px-3 py-2 font-mono text-xs font-bold text-blue-700 dark:border-dream-border dark:bg-dream-bg dark:text-dream-neon-blue">
          /{commandPreview}
        </div>

        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <button
            type="button"
            onClick={onDefer}
            disabled={loading}
            className="btn-puffy flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-bold text-gray-700 disabled:opacity-50 dark:text-gray-800"
          >
            <RotateCw size={14} />
            <span>{t('datapacks.live_defer_btn')}</span>
          </button>
          <button
            type="button"
            onClick={onApplyNow}
            disabled={loading}
            className="btn-puffy btn-puffy-green flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
          >
            {loading ? <LoadingSpinner size="sm" /> : <Terminal size={14} />}
            <span>{t('datapacks.live_apply_now_btn')}</span>
          </button>
        </div>
      </motion.div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact Yumekawa progress banner shown while item icons are actively generating or streaming on cold load.
 * JA: 初回読み込み時などアイテムアイコン画像の生成・取得が進行中の間に表示される進捗インジケーターバナー。
 */

import React from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import LoadingSpinner from '@/components/LoadingSpinner'

interface Props {
  /**
   * EN: Whether the banner should currently be visible.
   * JA: 進捗バナーを表示するかどうか。
   */
  visible: boolean
  /**
   * EN: Number of unique item icons that have finished loading or settled.
   * JA: 読み込みまたは生成が完了したユニークアイコン数。
   */
  doneCount: number
  /**
   * EN: Total number of unique item icons expected in the current view.
   * JA: 現在の表示タブで読み込み対象となっているユニークアイコン総数。
   */
  totalCount: number
}

/**
 * EN: Displays real-time icon generation progress with the unified spinner and pastel progress bar.
 * JA: 統一スピナーおよびパステルプログレスバーを用いてアイコン生成進捗をリアルタイム表示する。
 */
export default function PlayerIconLoadingBanner({
  visible,
  doneCount,
  totalCount,
}: Props) {
  const { t } = useI18n()
  const safeTotal = Math.max(1, totalCount)
  const rawPercent = Math.round((doneCount / safeTotal) * 100)
  // EN: Show a subtle leading fill at 0% so initial queue activity looks clearly responsive.
  // JA: 0件時点でも生成待機中で停止していないことが伝わるよう最小進捗幅を確保する。
  const barPercent = Math.min(100, Math.max(8, rawPercent))

  return (
    <AnimatePresence>
      {visible && totalCount > 0 && (
        <motion.div
          role="status"
          aria-live="polite"
          initial={{ opacity: 0, y: -4 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.2 }}
          className="rounded-2xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60 px-3.5 py-2.5 space-y-2 shadow-sm"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <LoadingSpinner size="sm" hideText className="py-0 shrink-0" />
              <span className="text-xs font-bold text-gray-700 dark:text-gray-200 truncate">
                {t('player_detail.icon_generating')}
              </span>
            </div>
            <span className="text-[11px] font-mono font-bold text-pastel-blue dark:text-dream-neon-blue shrink-0">
              {t('player_detail.icon_generating_progress', {
                done: doneCount,
                total: totalCount,
              })}
            </span>
          </div>

          <div className="h-3 w-full overflow-hidden rounded-full bg-pastel-blue/25 dark:bg-dream-surface">
            <div
              className="progress-bar transition-all duration-300"
              style={{ width: `${barPercent}%` }}
            />
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

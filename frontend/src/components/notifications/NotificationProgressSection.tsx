'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Notification progress bar section rendering main task completion and optional sub-task ETA bars.
 * JA: 通知カード内で全体の進捗バーおよびサブタスク別進捗・ETA バーを描画するサブコンポーネント。
 */

import { motion } from 'framer-motion'

interface ProgressBarProps {
  progress: number
  status: string
  variant?: 'main' | 'sub'
}

/**
 * EN: Render animated pill progress track tinted by notification lifecycle status.
 * JA: 通知ステータスに応じたグラデーションカラーのアニメーション付き進捗バーを描画する。
 */
function ProgressBar({
  progress,
  status,
  variant = 'main',
}: ProgressBarProps) {
  const color =
    status === 'success' ? 'from-green-300 to-green-400' :
    status === 'failed' ? 'from-red-300 to-red-400' :
    status === 'cancelled' ? 'from-gray-300 to-gray-400' :
    status === 'cancelling' ? 'from-amber-300 to-amber-400' :
    variant === 'sub' ? 'from-pastel-pink to-pastel-blue' :
    'from-pastel-blue to-pastel-pink'

  return (
    <div className={`relative ${variant === 'sub' ? 'h-1.5' : 'h-2'} w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg`}>
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
        transition={{ duration: 0.25, ease: 'easeOut' }}
        className={`h-full rounded-full bg-gradient-to-r ${color}`}
      />
    </div>
  )
}

interface NotificationProgressSectionProps {
  progress: number
  status: string
  isEventCard: boolean
  showSub: boolean
  subLabel: string
  showTaskCount: boolean
  taskIndex?: number
  taskTotal?: number
  subProgress?: number
  etaText: string
  t: (k: string, p?: any) => string
}

/**
 * EN: Render overall task progress bar and sub-task progress bar when applicable.
 * JA: イベント通知以外のジョブに対して全体進捗バーおよびサブタスク進捗バーを描画する。
 */
export default function NotificationProgressSection({
  progress,
  status,
  isEventCard,
  showSub,
  subLabel,
  showTaskCount,
  taskIndex,
  taskTotal,
  subProgress,
  etaText,
  t,
}: NotificationProgressSectionProps) {
  return (
    <>
      {!isEventCard && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[10px] font-bold text-gray-500 dark:text-gray-300">
            <span>
              {t('notifications.overall_progress')}
              {showTaskCount && <> · {t('notifications.task_count', { current: taskIndex, total: taskTotal })}</>}
            </span>
          </div>
          <ProgressBar progress={progress} status={status} variant="main" />
        </div>
      )}

      {showSub && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-[10px] font-bold text-pink-500/80 dark:text-pink-300/80">
            <span className="truncate">{subLabel || t('notifications.current_task')}</span>
            <span className="ml-2 flex shrink-0 items-center gap-2">
              {etaText && <span className="text-gray-400">{t('notifications.eta_label')}: {etaText}</span>}
              <span>{Math.max(0, Math.min(100, subProgress || 0))}%</span>
            </span>
          </div>
          <ProgressBar progress={subProgress || 0} status={status} variant="sub" />
        </div>
      )}
    </>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Progress indicator list for active mod uploads and installation tasks.
 * JA: 進行中のMODアップロードおよびインストールタスクの進捗表示コンポーネント。
 */

import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, X } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { translateI18nText } from '@/lib/utils'
import type { ModInstallTask } from '@/types/mods'

interface Props {
  uploadProgress: number | null
  uploadFilename: string
  activeTasks: ModInstallTask[]
  onDismissTask?: (taskId: string) => void
}

export default function ModTaskProgressList({
  uploadProgress,
  uploadFilename,
  activeTasks,
  onDismissTask,
}: Props) {
  const { t } = useI18n()

  if (activeTasks.length === 0 && uploadProgress === null) {
    return null
  }

  return (
    <div className="space-y-2">
      {uploadProgress !== null && (
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex items-center gap-4">
          {/* EN: Render compact icon-only spinner inside the 20px left indicator slot so label and padding do not overflow the card.
              JA: 左端の 20px インジケーター枠からはみ出さないようアイコンのみの小型スピナーを描画する。 */}
          <div className="w-5 h-5 flex items-center justify-center flex-shrink-0">
            <LoadingSpinner size="sm" hideText className="py-0" />
          </div>
          <div className="flex-1 min-w-0 flex flex-col gap-1.5">
            <div className="flex items-center justify-between">
              <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                {t('api.mods.uploading')}: {uploadFilename}
              </div>
              <div className="text-xs font-black text-gray-500 dark:text-gray-400 flex-shrink-0">{uploadProgress}%</div>
            </div>
            <div className="w-full bg-pastel-blue/20 dark:bg-dream-surface rounded-full h-1.5 overflow-hidden">
              <div className="bg-pastel-blue dark:bg-dream-neon-blue h-1.5 rounded-full transition-all duration-300" style={{ width: `${uploadProgress}%` }}></div>
            </div>
          </div>
        </motion.div>
      )}
      <AnimatePresence initial={false}>
        {activeTasks.map((task) => {
          const labelText = translateI18nText(task.label, t)
          const detailText = task.detail ? translateI18nText(task.detail, t) : ''
          const status = task.status ?? 'running'
          const isDone = status === 'done'
          const isError = status === 'error'
          const progressValue = isDone ? 100 : Math.max(0, Math.min(100, task.progress))

          const cardTone = isError
            ? 'border-red-200 dark:border-dream-neon-pink/40'
            : isDone
              ? 'border-green-200 dark:border-dream-neon-green/35'
              : ''
          const trackTone = isError
            ? 'bg-red-100 dark:bg-dream-surface'
            : isDone
              ? 'bg-pastel-green/25 dark:bg-dream-surface'
              : 'bg-pastel-blue/20 dark:bg-dream-surface'
          const barTone = isError
            ? 'bg-red-400 dark:bg-dream-neon-pink'
            : isDone
              ? 'bg-pastel-green dark:bg-dream-neon-green'
              : 'bg-pastel-blue dark:bg-dream-neon-blue'
          const detailTone = isError
            ? 'text-red-500 dark:text-dream-neon-pink'
            : isDone
              ? 'text-green-600 dark:text-dream-neon-green'
              : 'text-gray-500 dark:text-gray-400'

          return (
            <motion.div
              key={task.id}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className={`card-puffy p-3 flex items-center gap-4 ${cardTone}`}
            >
              <div className="w-5 h-5 flex items-center justify-center flex-shrink-0">
                {isError ? (
                  <AlertCircle className="w-5 h-5 text-red-500 dark:text-dream-neon-pink" />
                ) : isDone ? (
                  <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-dream-neon-green" />
                ) : (
                  <LoadingSpinner size="sm" hideText className="py-0" />
                )}
              </div>
              <div className="flex-1 min-w-0 flex flex-col gap-1.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                    {labelText}
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <span className="text-xs font-black text-gray-500 dark:text-gray-400">
                      {progressValue}%
                    </span>
                    {status !== 'running' && onDismissTask && (
                      <button
                        type="button"
                        onClick={() => onDismissTask(task.id)}
                        aria-label={t('common.close')}
                        title={t('common.close')}
                        className="p-1 rounded-xl text-gray-400 hover:text-gray-600 dark:text-gray-400 dark:hover:text-gray-200 hover:bg-pastel-blue/20 dark:hover:bg-dream-border/40 transition-colors"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
                <div className={`w-full ${trackTone} rounded-full h-1.5 overflow-hidden`}>
                  <div
                    className={`${barTone} h-1.5 rounded-full transition-all duration-300`}
                    style={{ width: `${progressValue}%` }}
                  />
                </div>
                {detailText && (
                  <div className={`text-[11px] font-bold truncate ${detailTone}`}>{detailText}</div>
                )}
              </div>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}

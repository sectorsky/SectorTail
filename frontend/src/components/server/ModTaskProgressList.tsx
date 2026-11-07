'use client'

/**
 * EN: Progress indicator list for active mod uploads and installation tasks.
 * JA: 進行中のMODアップロードおよびインストールタスクの進捗表示コンポーネント。
 */

import { motion } from 'framer-motion'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  uploadProgress: number | null
  uploadFilename: string
  activeTasks: { id: string; label: string; progress: number; detail?: string }[]
}

export default function ModTaskProgressList({
  uploadProgress,
  uploadFilename,
  activeTasks,
}: Props) {
  const { t } = useI18n()

  if (activeTasks.length === 0 && uploadProgress === null) {
    return null
  }

  return (
    <div className="space-y-2">
      {uploadProgress !== null && (
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex items-center gap-4">
          <div className="w-5 h-5 text-pastel-blue dark:text-dream-accent flex-shrink-0"><LoadingSpinner /></div>
          <div className="flex-1 min-w-0 flex flex-col gap-1.5">
            <div className="flex items-center justify-between">
              <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">
                {t('api.mods.uploading')}: {uploadFilename}
              </div>
              <div className="text-xs font-black text-gray-500 flex-shrink-0">{uploadProgress}%</div>
            </div>
            <div className="w-full bg-pastel-blue/20 dark:bg-dream-surface rounded-full h-1.5 overflow-hidden">
              <div className="bg-pastel-blue dark:bg-dream-accent h-1.5 rounded-full transition-all duration-300" style={{ width: `${uploadProgress}%` }}></div>
            </div>
          </div>
        </motion.div>
      )}
      {activeTasks.map((task) => (
        <motion.div key={task.id} initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="card-puffy p-3 flex items-center gap-4">
          <div className="w-5 h-5 text-pastel-blue dark:text-dream-accent flex-shrink-0"><LoadingSpinner /></div>
          <div className="flex-1 min-w-0 flex flex-col gap-1.5">
            <div className="flex items-center justify-between">
              <div className="font-bold text-sm text-gray-800 dark:text-gray-200 truncate pr-2">{task.label}</div>
              <div className="text-xs font-black text-gray-500 flex-shrink-0">{task.progress}%</div>
            </div>
            <div className="w-full bg-pastel-blue/20 dark:bg-dream-surface rounded-full h-1.5 overflow-hidden">
              <div className="bg-pastel-blue dark:bg-dream-accent h-1.5 rounded-full transition-all duration-300" style={{ width: `${task.progress}%` }}></div>
            </div>
            {task.detail && <div className="text-[11px] text-gray-500 font-bold truncate">{task.detail}</div>}
          </div>
        </motion.div>
      ))}
    </div>
  )
}

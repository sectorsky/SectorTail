'use client'
import { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Activity, X, CheckCircle2, Loader2, AlertCircle, ChevronDown, ChevronUp } from 'lucide-react'
import api from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

interface BgTask {
  id: string
  label: string
  type: string
  progress: number
  status: 'running' | 'done' | 'error'
  detail?: string
  created_at: string
}

function ProgressBar({ progress, status }: { progress: number; status: BgTask['status'] }) {
  const color =
    status === 'done'  ? 'from-green-300 to-green-400' :
    status === 'error' ? 'from-red-300 to-red-400' :
    'from-pastel-blue to-pastel-pink'
  return (
    <div className="w-full h-1.5 bg-gray-100 dark:bg-dream-bg rounded-full overflow-hidden">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${progress}%` }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className={`h-full rounded-full bg-gradient-to-r ${color}`}
      />
    </div>
  )
}

export default function TaskOverlay() {
  const { t } = useI18n()
  const [tasks,     setTasks]     = useState<BgTask[]>([])
  const [open,      setOpen]      = useState(false)
  const [collapsed, setCollapsed] = useState(false)

  const poll = useCallback(async () => {
    try {
      const res = await api.get('/tasks/')
      setTasks(res.data.tasks ?? [])
    } catch {}
  }, [])

  useEffect(() => {
    poll()
    const timer = setInterval(poll, 2000)
    return () => clearInterval(timer)
  }, [poll])

  const running = tasks.filter(t => t.status === 'running').length

  return (
    <>
      {/* フローティングボタン（右下固定） */}
      <motion.button
        whileHover={{ scale: 1.06 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => setOpen(true)}
        className={[
          'fixed bottom-5 right-5 z-40 flex items-center gap-2 px-4 py-2.5 rounded-2xl',
          'font-bold text-sm shadow-puffy transition-all select-none',
          running > 0
            ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-700'
            : 'bg-white dark:bg-dream-surface border-2 border-pastel-blue/30 text-gray-500 dark:text-gray-300',
        ].join(' ')}
        title={t('tasks.title')}
      >
        <Activity size={15} className={running > 0 ? 'animate-pulse' : ''} />
        {t('tasks.button')}
        {running > 0 && (
          <span className="w-5 h-5 bg-blue-500 text-white rounded-full text-xs flex items-center justify-center font-black leading-none">
            {running}
          </span>
        )}
      </motion.button>

      {/* オーバーレイ */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-end sm:items-center sm:justify-end p-4 sm:p-6 bg-black/30 backdrop-blur-sm"
            onClick={e => e.target === e.currentTarget && setOpen(false)}
          >
            <motion.div
              initial={{ y: 40, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 40, opacity: 0 }}
              transition={{ type: 'spring', damping: 28, stiffness: 320 }}
              className="card-puffy w-full max-w-sm overflow-hidden"
            >
              {/* ヘッダー */}
              <div className="flex items-center justify-between px-5 py-4 border-b border-pastel-blue/20 dark:border-dream-border">
                <div className="flex items-center gap-2">
                  <Activity size={17} className={running > 0 ? 'text-blue-400 animate-pulse' : 'text-gray-400'} />
                  <h3 className="font-black text-gray-800 dark:text-white">{t('tasks.title')}</h3>
                  {running > 0 && (
                    <span className="px-2 py-0.5 bg-blue-100 text-blue-600 rounded-full text-xs font-black">
                      {t('tasks.running_count', { count: running })}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => setCollapsed(v => !v)}
                    className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400"
                  >
                    {collapsed ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
                  </button>
                  <button
                    onClick={() => setOpen(false)}
                    className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400"
                  >
                    <X size={15} />
                  </button>
                </div>
              </div>

              <AnimatePresence initial={false}>
                {!collapsed && (
                  <motion.div
                    key="body"
                    initial={{ height: 0 }}
                    animate={{ height: 'auto' }}
                    exit={{ height: 0 }}
                    className="overflow-hidden"
                  >
                    <div className="max-h-72 overflow-y-auto px-4 py-3 space-y-3">
                      {tasks.length === 0 ? (
                        <div className="text-center py-8 text-gray-400">
                          <CheckCircle2 size={28} className="mx-auto mb-2 opacity-30" />
                          <p className="text-sm font-semibold">{t('tasks.empty')}</p>
                        </div>
                      ) : tasks.map(task => (
                        <motion.div
                          key={task.id}
                          layout
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0 }}
                          className="bg-pastel-blue/10 dark:bg-dream-bg rounded-2xl p-3 space-y-1.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5 min-w-0">
                              {task.status === 'running' && <Loader2 size={13} className="animate-spin text-blue-400 flex-shrink-0" />}
                              {task.status === 'done'    && <CheckCircle2 size={13} className="text-green-400 flex-shrink-0" />}
                              {task.status === 'error'   && <AlertCircle  size={13} className="text-red-400 flex-shrink-0" />}
                              <span className="font-bold text-sm text-gray-700 dark:text-white truncate">{task.label}</span>
                            </div>
                            <span className="text-xs font-black text-gray-500 flex-shrink-0">{task.progress}%</span>
                          </div>
                          <ProgressBar progress={task.progress} status={task.status} />
                          {task.detail && (
                            <p className="text-xs text-gray-400 truncate">{task.detail}</p>
                          )}
                        </motion.div>
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  )
}

'use client'

/**
 * EN: Background task overlay popup and periodic polling hook for task state management.
 * JA: バックグラウンドタスクの進捗ポップアップ表示および定期ポーリングフックを提供するコンポーネント。
 */
import { useEffect, useState, useCallback, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Activity, X, CheckCircle2, Loader2, AlertCircle, ChevronDown, ChevronUp, Link } from 'lucide-react'
import api, { isDocumentHidden, isBackgroundNetworkError } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

export interface BgTask {
  id: string
  label: string
  type: string
  progress: number
  status: 'running' | 'done' | 'error'
  detail?: string
  server_id?: string
  created_at: string
}

function ProgressBar({ progress, status }: { progress: number; status: BgTask['status'] }) {
  const color =
    status === 'done'  ? 'from-green-300 to-green-400' :
    status === 'error' ? 'from-red-300 to-red-400' :
    'from-pastel-blue to-pastel-pink'
  return (
    <div className="relative w-full h-2 bg-gray-100 dark:bg-dream-bg rounded-full overflow-hidden">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${progress}%` }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className={`h-full rounded-full bg-gradient-to-r ${color}`}
      />
    </div>
  )
}

function isUrl(s: string): boolean {
  return s.startsWith('http://') || s.startsWith('https://')
}

// EN: Translates task details formatted as 'i18n:<key>?param=value' using client dictionary.
// JA: 'i18n:<key>?param=value' 形式で渡されるタスク詳細をクライアント辞書で解決します。
function translateI18nText(
  raw: string,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  if (!raw || !raw.startsWith('i18n:')) return raw
  const body = raw.slice('i18n:'.length)
  const qIndex = body.indexOf('?')
  const key = qIndex >= 0 ? body.slice(0, qIndex) : body
  const params: Record<string, string | number> = {}
  if (qIndex >= 0) {
    try {
      const sp = new URLSearchParams(body.slice(qIndex + 1))
      sp.forEach((value, name) => { params[name] = value })
    } catch {
      /* noop */
    }
  }
  return t(key, params) || key
}

function shortenUrl(url: string): string {
  try {
    const u = new URL(url)
    const parts = u.pathname.split('/').filter(Boolean)
    const filename = parts[parts.length - 1] || ''
    return `${u.hostname}/…/${filename}`
  } catch {
    return url.length > 60 ? url.slice(0, 57) + '…' : url
  }
}

interface Props {
  open: boolean
  onClose: () => void
  tasks: BgTask[]
}

/**
 * EN: TaskPopup renders the floating modal with progress bars and task statuses.
 * JA: 各タスクの進捗バーと実行ステータスを表示するフローティングモーダルを描画します。
 */
export function TaskPopup({ open, onClose, tasks }: Props) {
  const { t } = useI18n()
  const [collapsed, setCollapsed] = useState(false)
  const running = tasks.filter(t => t.status === 'running').length

  const formatDetail = (task: BgTask): string | null => {
    if (!task.detail) return null
    if (task.detail === 'done')  return t('tasks.status_done')
    if (task.detail === 'error') return t('tasks.status_error')
    if (isUrl(task.detail)) return null
    // EN: Resolve parameterized i18n keys into current display language.
    // JA: パラメータ付き i18n キーを表示言語で翻訳して表示。
    if (task.detail.startsWith('i18n:')) return translateI18nText(task.detail, t)
    return task.detail
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          // モバイルでもヘッダー直下に表示されるよう items-start に統一
          className="fixed inset-0 z-50 flex items-start justify-end p-4 pt-[64px] bg-black/30 backdrop-blur-sm"
          onClick={e => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: -20, opacity: 0 }}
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
                    {t('tasks.running_count').replace('{count}', String(running))}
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
                  onClick={onClose}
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
                  <div className="max-h-80 overflow-y-auto px-4 py-3 space-y-3">
                    {tasks.length === 0 ? (
                      <div className="text-center py-8 text-gray-400">
                        <CheckCircle2 size={28} className="mx-auto mb-2 opacity-30" />
                        <p className="text-sm font-semibold">{t('tasks.empty')}</p>
                      </div>
                    ) : tasks.map(task => {
                      const detailText = formatDetail(task)
                      const urlDetail  = task.detail && isUrl(task.detail) ? task.detail : null

                      return (
                        <motion.div
                          key={task.id}
                          layout
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0 }}
                          className="bg-pastel-blue/10 dark:bg-dream-bg rounded-2xl p-3 space-y-2"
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

                          {urlDetail && (
                            <div className="flex items-start gap-1.5 mt-0.5">
                              <Link size={10} className="text-gray-400 flex-shrink-0 mt-0.5" />
                              <p className="text-xs text-blue-400 font-mono truncate" title={urlDetail}>
                                {shortenUrl(urlDetail)}
                              </p>
                            </div>
                          )}

                          {detailText && (
                            <p className={`text-xs truncate ${
                              task.status === 'error' ? 'text-red-400' :
                              task.status === 'done'  ? 'text-green-500' :
                              'text-gray-400'
                            }`}>
                              {detailText}
                            </p>
                          )}
                        </motion.div>
                      )
                    })}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

/**
 * EN: Backward compatibility stub for TaskOverlay; controls are managed by Header.
 * JA: TaskOverlay の後方互換ラッパー（ヘッダーで一元管理されるため空コンポーネントとして配置）。
 */
export default function TaskOverlay() {
  return null
}

/**
 * EN: Hook providing polling logic for active background tasks and running count.
 * JA: 実行中のバックグラウンドタスク一覧および件数をポーリング取得するカスタムフック。
 */
export function useTaskPoller() {
  const [tasks, setTasks] = useState<BgTask[]>([])
  const inFlightRef = useRef(false)

  const poll = useCallback(async () => {
    if (isDocumentHidden() || inFlightRef.current) return
    inFlightRef.current = true
    try {
      const res = await api.get('/tasks/')
      setTasks(res.data.tasks ?? [])
    } catch (err) {
      if (!isBackgroundNetworkError(err)) {
        // バックグラウンド起因以外のエラー
      }
    } finally {
      inFlightRef.current = false
    }
  }, [])

  useEffect(() => {
    poll()
    let timer = setInterval(poll, 2000)

    const handleVisibilityChange = () => {
      if (!isDocumentHidden()) {
        clearInterval(timer)
        void poll()
        timer = setInterval(poll, 2000)
      }
    }

    const handleTaskStarted = () => {
      void poll()
      setTimeout(() => { void poll() }, 500)
      setTimeout(() => { void poll() }, 1500)
    }

    window.addEventListener('task-started', handleTaskStarted)
    document.addEventListener('visibilitychange', handleVisibilityChange)

    return () => {
      clearInterval(timer)
      window.removeEventListener('task-started', handleTaskStarted)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [poll])

  return { tasks, runningCount: tasks.filter(t => t.status === 'running').length }
}

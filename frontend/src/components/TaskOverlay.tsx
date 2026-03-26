'use client'
/**
 * TaskOverlay.tsx — 機能強化版
 *
 * [機能改善] ダウンロード進捗の可視化:
 *   - type="download" のタスクで detail が URL の場合、URLを省略表示する
 *   - プログレスバーに数値%を重ねて表示
 *   - detail が "done"/"error" のときは i18n キーに変換して表示
 *   - 実行中タスクが存在する場合はボタンを自動展開（open=true）
 */
import { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Activity, X, CheckCircle2, Loader2, AlertCircle, ChevronDown, ChevronUp, Link } from 'lucide-react'
import api from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

interface BgTask {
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

/** URL かどうかを判定 */
function isUrl(s: string): boolean {
  return s.startsWith('http://') || s.startsWith('https://')
}

/** URL を省略表示 (ドメイン + 末尾ファイル名) */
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

export default function TaskOverlay() {
  const { t } = useI18n()
  const [tasks,     setTasks]     = useState<BgTask[]>([])
  const [open,      setOpen]      = useState(false)
  const [collapsed, setCollapsed] = useState(false)

  const poll = useCallback(async () => {
    try {
      const res = await api.get('/tasks/')
      const newTasks: BgTask[] = res.data.tasks ?? []
      setTasks(newTasks)
      // [UX改善] 実行中タスクが出現しても自動展開しない（ユーザーの作業を阻害するため）
      // 代わりにサイドバーのバッジで件数を通知する
    } catch {}
  }, [])

  useEffect(() => {
    poll()
    const timer = setInterval(poll, 2000)
    // サーバー作成直後に task-started イベントが発火されたら即時ポーリング
    const handleTaskStarted = () => {
      poll()
      // さらに 500ms 後にも再ポーリング（バックグラウンド登録の遅延を吸収）
      setTimeout(poll, 500)
      setTimeout(poll, 1500)
    }
    window.addEventListener('task-started', handleTaskStarted)
    return () => {
      clearInterval(timer)
      window.removeEventListener('task-started', handleTaskStarted)
    }
  }, [poll])

  const running = tasks.filter(t => t.status === 'running').length

  /** detail テキストの表示用変換 */
  const formatDetail = (task: BgTask): string | null => {
    if (!task.detail) return null
    // "done" / "error" は i18n キーに変換
    if (task.detail === 'done')  return t('tasks.status_done')
    if (task.detail === 'error') return t('tasks.status_error')
    // URL はそのまま shortenUrl で表示（別途 URL 行で表示するためここでは null）
    if (isUrl(task.detail)) return null
    return task.detail
  }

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
                            {/* タスク名 + ステータスアイコン + % */}
                            <div className="flex items-center justify-between gap-2">
                              <div className="flex items-center gap-1.5 min-w-0">
                                {task.status === 'running' && <Loader2 size={13} className="animate-spin text-blue-400 flex-shrink-0" />}
                                {task.status === 'done'    && <CheckCircle2 size={13} className="text-green-400 flex-shrink-0" />}
                                {task.status === 'error'   && <AlertCircle  size={13} className="text-red-400 flex-shrink-0" />}
                                <span className="font-bold text-sm text-gray-700 dark:text-white truncate">{task.label}</span>
                              </div>
                              <span className="text-xs font-black text-gray-500 flex-shrink-0">{task.progress}%</span>
                            </div>

                            {/* プログレスバー */}
                            <ProgressBar progress={task.progress} status={task.status} />

                            {/* ダウンロード URL 表示（type=download かつ detail が URL の場合） */}
                            {urlDetail && (
                              <div className="flex items-start gap-1.5 mt-0.5">
                                <Link size={10} className="text-gray-400 flex-shrink-0 mt-0.5" />
                                <p
                                  className="text-xs text-blue-400 font-mono truncate"
                                  title={urlDetail}
                                >
                                  {shortenUrl(urlDetail)}
                                </p>
                              </div>
                            )}

                            {/* その他の詳細テキスト */}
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
    </>
  )
}

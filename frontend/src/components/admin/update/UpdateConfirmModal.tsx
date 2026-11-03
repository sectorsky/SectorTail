'use client'
/**
 * UpdateConfirmModal — オンライン更新・手動ZIP更新・ロールバック実行確認モーダル
 *
 * DESIGN.md / AGENTS.md 準拠:
 *   - オーバーレイ: bg-black/40 backdrop-blur-sm
 *   - パネル: .card-puffy + framer-motion (scale 0.9->1, y 20->0, spring damping 26, stiffness 310)
 */
import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, ArrowRight, Database, RotateCcw, Server, Sparkles, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import type { ConfirmModalRequest } from '@/hooks/useSystemUpdateExecution'

interface UpdateConfirmModalProps {
  request: ConfirmModalRequest | null
  runningServersCount: number
  submitting: boolean
  onCancel: () => void
  onConfirm: (options: { stopRunningServers: boolean; restoreDb: boolean }) => void
}

export default function UpdateConfirmModal({
  request,
  runningServersCount,
  submitting,
  onCancel,
  onConfirm,
}: UpdateConfirmModalProps) {
  const { t } = useI18n()
  const [stopRunningServers, setStopRunningServers] = useState(true)
  const [restoreDb, setRestoreDb] = useState(true)

  useEffect(() => {
    if (!request) return
    setStopRunningServers(true)
    setRestoreDb(true)
  }, [request])

  useEffect(() => {
    if (!request) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) {
        onCancel()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [request, submitting, onCancel])

  const isRollback = request?.kind === 'rollback'
  const mustStopConflict = runningServersCount > 0 && !stopRunningServers

  const titleKey =
    request?.kind === 'online'
      ? 'update.confirm.online_title'
      : request?.kind === 'manual_zip'
        ? 'update.confirm.zip_title'
        : 'update.confirm.rollback_title'

  const descKey =
    request?.kind === 'online'
      ? 'update.confirm.online_desc'
      : request?.kind === 'manual_zip'
        ? 'update.confirm.zip_desc'
        : 'update.confirm.rollback_desc'

  return (
    <AnimatePresence>
      {request && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={(e) => {
            if (e.target === e.currentTarget && !submitting) onCancel()
          }}
          className="fixed inset-0 z-[10000] flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
        >
          <motion.div
            initial={{ scale: 0.9, y: 20, opacity: 0 }}
            animate={{ scale: 1, y: 0, opacity: 1 }}
            exit={{ scale: 0.9, y: 20, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-lg p-6 space-y-5"
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-2.5">
                {isRollback ? (
                  <RotateCcw size={22} className="text-purple-500 dark:text-dream-neon-purple flex-shrink-0" />
                ) : (
                  <Sparkles size={22} className="text-amber-500 dark:text-dream-neon-yellow flex-shrink-0" />
                )}
                <h3 className="text-lg font-black text-gray-800 dark:text-white">
                  {t(titleKey)}
                </h3>
              </div>
              <button
                type="button"
                onClick={onCancel}
                disabled={submitting}
                aria-label={t('common.cancel')}
                className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg disabled:opacity-50"
              >
                <X size={18} />
              </button>
            </div>

            <p className="text-sm font-semibold leading-relaxed text-gray-600 dark:text-gray-300">
              {t(descKey)}
            </p>

            {/* バージョン遷移サマリー */}
            <div className="rounded-2xl border border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/15 dark:bg-dream-bg/70 p-4 space-y-2">
              <div className="flex items-center justify-center gap-3 text-base font-black text-gray-800 dark:text-white">
                <span>v{request.currentVersion}</span>
                <ArrowRight size={18} className="text-gray-400" />
                <span className="text-blue-600 dark:text-dream-neon-blue">
                  v{request.targetVersion}
                </span>
              </div>
              {request.filename && (
                <p className="text-center text-xs font-semibold text-gray-500 dark:text-gray-400 truncate">
                  {request.filename}
                </p>
              )}
            </div>

            {/* オプションチェックボックス群 */}
            <div className="space-y-3">
              {isRollback && (
                <label className="flex items-start gap-3 rounded-2xl border border-pastel-purple/50 dark:border-dream-border bg-pastel-purple/15 dark:bg-dream-surface p-3.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={restoreDb}
                    onChange={(e) => setRestoreDb(e.target.checked)}
                    disabled={submitting}
                    className="mt-0.5 h-4 w-4 rounded accent-purple-500 flex-shrink-0"
                  />
                  <div className="space-y-0.5 text-xs">
                    <span className="flex items-center gap-1.5 font-black text-gray-800 dark:text-white">
                      <Database size={13} className="text-purple-500 dark:text-dream-neon-purple" />
                      {t('update.rollback.restore_db_label')}
                    </span>
                    <p className="font-semibold text-gray-500 dark:text-gray-400">
                      {t('update.rollback.restore_db_hint')}
                    </p>
                  </div>
                </label>
              )}

              {runningServersCount > 0 && (
                <label className="flex items-start gap-3 rounded-2xl border border-amber-300/70 dark:border-dream-neon-yellow/40 bg-pastel-yellow/50 dark:bg-dream-neon-yellow/10 p-3.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={stopRunningServers}
                    onChange={(e) => setStopRunningServers(e.target.checked)}
                    disabled={submitting}
                    className="mt-0.5 h-4 w-4 rounded accent-amber-500 flex-shrink-0"
                  />
                  <div className="space-y-0.5 text-xs">
                    <span className="flex items-center gap-1.5 font-black text-amber-900 dark:text-dream-neon-yellow">
                      <Server size={13} />
                      {t('update.confirm.stop_servers_label', { count: runningServersCount })}
                    </span>
                    <p className="font-semibold text-amber-800/80 dark:text-gray-300">
                      {t('update.confirm.stop_servers_hint')}
                    </p>
                  </div>
                </label>
              )}

              {mustStopConflict && (
                <div className="flex items-center gap-2 rounded-xl bg-red-50 dark:bg-red-950/40 px-3 py-2 text-xs font-bold text-red-600 dark:text-red-300">
                  <AlertTriangle size={14} className="flex-shrink-0" />
                  <span>{t('update.confirm.must_stop_warning')}</span>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-end gap-3 pt-1">
              <button
                type="button"
                onClick={onCancel}
                disabled={submitting}
                className="rounded-2xl border-2 border-pastel-blue/50 dark:border-dream-border bg-white dark:bg-dream-surface px-5 py-2.5 text-sm font-black text-gray-700 dark:text-gray-200 shadow-sm hover:bg-pastel-blue/15 dark:hover:bg-dream-bg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {t('common.cancel')}
              </button>

              <button
                type="button"
                onClick={() => onConfirm({ stopRunningServers, restoreDb })}
                disabled={submitting || mustStopConflict}
                className={`${
                  isRollback ? 'btn-puffy btn-puffy-violet' : 'btn-puffy btn-puffy-green'
                } px-6 py-2.5 text-sm font-black text-gray-800 disabled:opacity-50 disabled:cursor-not-allowed`}
              >
                {submitting
                  ? t('update.confirm.starting_btn')
                  : isRollback
                    ? t('update.confirm.execute_rollback_btn')
                    : t('update.confirm.execute_update_btn')}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Fullscreen overlay monitoring update execution progress, restart countdown, and automatic reload.
 * JA: 更新処理の進行状況、再起動待機カウントダウン、および自動リロードを監視・表示する全画面オーバーレイ。
 */
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldCheck } from 'lucide-react'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { translateI18nText } from '@/lib/utils'
import type { ExecutionPhase } from '@/hooks/useSystemUpdateExecution'
import type { SystemUpdateJobStatus } from '@/types'

interface UpdateRestartOverlayProps {
  phase: ExecutionPhase
  job: SystemUpdateJobStatus | null
  restartElapsedSec: number
  onDismissFailed: () => void
  onManualReload: () => void
}

function resolveStageIndex(phase: ExecutionPhase, step: string | null | undefined): number {
  if (phase === 'restarting' || phase === 'reloading' || step === 'completed') return 4
  switch (step) {
    case 'preflight':
    case 'stop_servers':
      return 0
    case 'snapshot':
      return 1
    case 'download':
    case 'verify_checksum':
    case 'extract':
    case 'apply_sync':
    case 'restore_snapshot':
      return 2
    case 'pip_install':
    case 'sync_app_info':
    case 'npm_install':
    case 'npm_build':
    case 'auto_rollback':
      return 3
    default:
      return 0
  }
}

export default function UpdateRestartOverlay({
  phase,
  job,
  restartElapsedSec,
  onDismissFailed,
  onManualReload,
}: UpdateRestartOverlayProps) {
  const { t } = useI18n()
  const visible = phase === 'running' || phase === 'restarting' || phase === 'reloading' || phase === 'failed'
  const isRollback = job?.mode === 'rollback'
  const isRestarting = phase === 'restarting' || phase === 'reloading'
  const isFailed = phase === 'failed'

  const stageKeys = isRollback
    ? [
        'update.progress.step_stop_servers',
        'update.progress.step_prepare_rollback',
        'update.progress.step_restore_snapshot',
        'update.progress.step_build',
        'update.progress.step_restart',
      ]
    : [
        'update.progress.step_stop_servers',
        'update.progress.step_snapshot',
        'update.progress.step_extract',
        'update.progress.step_build',
        'update.progress.step_restart',
      ]

  const activeStage = resolveStageIndex(phase, job?.step)
  const progressPercent = isRestarting ? 100 : Math.max(5, Math.min(100, job?.progress ?? 10))

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[10001] flex items-center justify-center bg-black/50 backdrop-blur-md p-4"
        >
          <motion.div
            initial={{ scale: 0.9, y: 20, opacity: 0 }}
            animate={{ scale: 1, y: 0, opacity: 1 }}
            exit={{ scale: 0.9, y: 20, opacity: 0 }}
            transition={{ type: 'spring', damping: 26, stiffness: 310 }}
            className="card-puffy w-full max-w-lg p-6 sm:p-7 space-y-6"
          >
            {isFailed ? (
              /* EN: Failure state notification (automatic rollback completed, process running). JA: 失敗時の通知（自動ロールバック完了・プロセス継続中）。 */
              <div className="space-y-4">
                <div className="flex items-center gap-3">
                  <div className="h-11 w-11 rounded-2xl bg-red-100 dark:bg-red-950/50 flex items-center justify-center flex-shrink-0">
                    <AlertTriangle size={22} className="text-red-500 dark:text-red-400" />
                  </div>
                  <div>
                    <h3 className="text-lg font-black text-gray-800 dark:text-white">
                      {t('update.progress.failed_title')}
                    </h3>
                    <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                      {t('update.progress.failed_subtitle')}
                    </p>
                  </div>
                </div>

                {job?.rolled_back && (
                  <div className="flex items-start gap-2.5 rounded-2xl border border-pastel-green/60 dark:border-dream-neon-green/40 bg-pastel-green/25 dark:bg-dream-neon-green/10 p-3.5 text-xs font-bold text-emerald-800 dark:text-dream-neon-green">
                    <ShieldCheck size={16} className="flex-shrink-0 mt-0.5" />
                    <span>{t('update.progress.auto_rolled_back_notice')}</span>
                  </div>
                )}

                {job?.error && (
                  <pre className="max-h-40 overflow-y-auto whitespace-pre-wrap break-words rounded-2xl bg-gray-900 dark:bg-dream-bg p-3.5 font-mono text-xs text-red-300">
                    {translateI18nText(job.error, t)}
                  </pre>
                )}

                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={onDismissFailed}
                    className="btn-puffy px-6 py-2.5 text-sm font-black text-gray-800"
                  >
                    {t('common.close')}
                  </button>
                </div>
              </div>
            ) : (
              /* 進行中 または 再起動待機中 */
              <>
                <div className="flex flex-col items-center text-center gap-3">
                  <PuffySpinnerVisual sizeClass="w-14 h-14" />

                  <div className="space-y-1">
                    <h3 className="text-lg font-black text-gray-800 dark:text-white">
                      {phase === 'reloading'
                        ? t('update.progress.reloading_title')
                        : isRestarting
                          ? t('update.progress.restarting_message')
                          : isRollback
                            ? t('update.progress.running_rollback_title')
                            : t('update.progress.running_update_title')}
                    </h3>
                    <p className="text-xs font-semibold text-gray-500 dark:text-gray-300">
                      {isRestarting
                        ? t('update.progress.restarting_submessage')
                        : t('update.progress.do_not_close_notice')}
                    </p>
                  </div>

                  {/* EN: Three-dot loading animation via .loading-dot class. JA: .loading-dot クラスによる3点アニメーション。 */}
                  <div className="flex gap-1.5 justify-center pt-0.5" aria-hidden="true">
                    <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--1" />
                    <div className="w-2 h-2 bg-pastel-blue rounded-full loading-dot loading-dot--2" />
                    <div className="w-2 h-2 bg-pastel-pink rounded-full loading-dot loading-dot--3" />
                  </div>
                </div>

                {/* EN: Progress bar and task identifier. JA: プログレスバーおよびタスク識別子。 */}
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-bold text-gray-500 dark:text-gray-400">
                    <span>
                      {job?.target_version ? `→ v${job.target_version}` : ''}
                    </span>
                    <span>{progressPercent}%</span>
                  </div>
                  <div className="h-3 w-full overflow-hidden rounded-full bg-pastel-blue/25 dark:bg-dream-bg">
                    <motion.div
                      className="progress-bar"
                      initial={{ width: '5%' }}
                      animate={{ width: `${progressPercent}%` }}
                      transition={{ duration: 0.35 }}
                    />
                  </div>
                </div>

                {/* 5段階ステップインジケータ */}
                <ol className="space-y-2 rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-bg/60 p-4">
                  {stageKeys.map((key, idx) => {
                    const done = idx < activeStage || phase === 'reloading'
                    const current = idx === activeStage && phase !== 'reloading'
                    return (
                      <li
                        key={key}
                        className={`flex items-center gap-2.5 text-xs font-bold transition-colors ${
                          done
                            ? 'text-emerald-600 dark:text-dream-neon-green'
                            : current
                              ? 'text-blue-600 dark:text-dream-neon-blue font-black'
                              : 'text-gray-400 dark:text-gray-500'
                        }`}
                      >
                        {done ? (
                          <CheckCircle2 size={15} className="flex-shrink-0" />
                        ) : current ? (
                          <span className="h-3.5 w-3.5 rounded-full border-2 border-blue-500 dark:border-dream-neon-blue border-t-transparent animate-spin flex-shrink-0" />
                        ) : (
                          <span className="h-3.5 w-3.5 rounded-full border-2 border-gray-300 dark:border-dream-border flex-shrink-0" />
                        )}
                        <span>{t(key)}</span>
                      </li>
                    )
                  })}
                </ol>

                {!isRestarting && job?.step === 'auto_rollback' && (
                  <div className="flex items-start gap-2.5 rounded-2xl border border-amber-300/70 dark:border-dream-neon-yellow/40 bg-pastel-yellow/50 dark:bg-dream-neon-yellow/10 p-3.5 text-xs font-bold text-amber-900 dark:text-dream-neon-yellow">
                    <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" />
                    <span>{t('update.progress.auto_rolling_back_notice')}</span>
                  </div>
                )}

                {isRestarting && restartElapsedSec >= 45 && (
                  <div className="rounded-2xl border border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface p-3.5 flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs font-semibold text-gray-600 dark:text-gray-300">
                      {t('update.progress.long_wait_hint')}
                    </p>
                    <button
                      type="button"
                      onClick={onManualReload}
                      className="btn-puffy inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-black text-gray-800"
                    >
                      <RefreshCw size={13} />
                      <span>{t('update.progress.manual_reload_btn')}</span>
                    </button>
                  </div>
                )}
              </>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

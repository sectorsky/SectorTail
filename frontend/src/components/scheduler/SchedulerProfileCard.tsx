'use client'

/**
 * EN: Shared scheduler profile summary card with run, dry-run test, history, duplicate, export, toggle, edit, and delete actions.
 * JA: 即時実行、ドライラン検証、履歴表示、複製、JSON エクスポート、有効切替、編集、削除操作を備えた共有プロファイルカード。
 */

import Link from 'next/link'
import { motion } from 'framer-motion'
import {
  Copy,
  Download,
  FlaskConical,
  History,
  Settings,
  ToggleLeft,
  ToggleRight,
  Trash2,
  Zap,
} from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { buildSchedulerLastRunLabel, buildSchedulerTriggerSummary } from '@/lib/schedulerUi'
import { formatDate, langToBcp47 } from '@/lib/utils'

const ICON_BUTTON =
  'flex h-10 w-10 items-center justify-center rounded-2xl border border-white/60 bg-white/80 text-gray-500 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:border-white/10 dark:bg-dream-bg/80 dark:text-gray-200 dark:hover:bg-dream-surface disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 disabled:hover:bg-white/80 dark:disabled:hover:bg-dream-bg/80'

interface SchedulerProfileCardProps {
  profile: any
  testHref: string
  isRunning: boolean
  canExecute: boolean
  canWrite: boolean
  onRunNow: () => void
  onHistory: () => void
  onDuplicate: () => void
  onExport: () => void
  onToggle: () => void
  onEdit: () => void
  onDelete: () => void
}

/**
 * EN: Render unified scheduler profile card across global and per-server scheduler management views.
 * JA: 全体およびサーバー個別スケジューラー管理画面で共通利用するプロファイルカードを描画する。
 */
export default function SchedulerProfileCard({
  profile,
  testHref,
  isRunning,
  canExecute,
  canWrite,
  onRunNow,
  onHistory,
  onDuplicate,
  onExport,
  onToggle,
  onEdit,
  onDelete,
}: SchedulerProfileCardProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  let taskCount = 0
  try {
    taskCount = JSON.parse(profile.tasks || '[]').length
  } catch {
    taskCount = 0
  }

  return (
    <div className={`card-puffy flex flex-col p-5 ${!profile.is_enabled ? 'opacity-70' : ''}`}>
      <div className="mb-3 flex items-start justify-between gap-3">
        <h3 className="truncate font-bold text-gray-800 dark:text-white">{profile.name}</h3>
        <div className="flex flex-wrap justify-end gap-1.5">
          {canExecute && (
            <button
              type="button"
              onClick={onRunNow}
              disabled={isRunning}
              className={`${ICON_BUTTON} text-amber-500 hover:bg-amber-50 dark:text-amber-300 dark:hover:bg-amber-500/10`}
              title={t('scheduler.run_now_title')}
              aria-label={t('scheduler.run_now')}
            >
              {isRunning ? (
                <motion.span
                  animate={{ rotate: 360 }}
                  transition={{ repeat: Infinity, duration: 1.2, ease: 'linear' }}
                  className="inline-flex"
                >
                  <Zap size={16} />
                </motion.span>
              ) : (
                <Zap size={16} />
              )}
            </button>
          )}
          <Link
            href={testHref}
            className={`${ICON_BUTTON} text-violet-500 hover:bg-violet-50 dark:text-violet-300 dark:hover:bg-violet-500/10`}
            title={t('scheduler.test_console.test_this_profile')}
            aria-label={t('scheduler.test_console.test_this_profile')}
          >
            <FlaskConical size={16} />
          </Link>
          <button
            type="button"
            onClick={onHistory}
            className={`${ICON_BUTTON} text-sky-500 hover:bg-sky-50 dark:text-sky-300 dark:hover:bg-sky-500/10`}
            title={t('scheduler.history.open_button')}
            aria-label={t('scheduler.history.open_button')}
          >
            <History size={16} />
          </button>
          <button
            type="button"
            onClick={onExport}
            className={ICON_BUTTON}
            title={t('scheduler.export_json')}
            aria-label={t('scheduler.export_json')}
          >
            <Download size={16} />
          </button>
          {canWrite && (
            <>
              <button
                type="button"
                onClick={onDuplicate}
                className={ICON_BUTTON}
                title={t('scheduler.duplicate_profile')}
                aria-label={t('scheduler.duplicate_profile')}
              >
                <Copy size={16} />
              </button>
              <button
                type="button"
                onClick={onToggle}
                className={`${ICON_BUTTON} ${
                  profile.is_enabled
                    ? 'text-emerald-500 hover:bg-emerald-50 dark:text-emerald-300 dark:hover:bg-emerald-500/10'
                    : ''
                }`}
                title={profile.is_enabled ? t('scheduler.disable_title') : t('scheduler.enable_title')}
              >
                {profile.is_enabled ? <ToggleRight size={22} /> : <ToggleLeft size={22} />}
              </button>
              <button
                type="button"
                onClick={onEdit}
                className={ICON_BUTTON}
                title={t('common.edit')}
              >
                <Settings size={16} />
              </button>
              <button
                type="button"
                onClick={onDelete}
                className={`${ICON_BUTTON} text-red-400 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10`}
                title={t('common.delete')}
              >
                <Trash2 size={16} />
              </button>
            </>
          )}
        </div>
      </div>
      <div className="mb-2 flex-1 space-y-2 text-xs text-gray-500 dark:text-gray-400">
        <p className="inline-block rounded-2xl bg-pastel-blue/20 px-3 py-2 font-mono dark:bg-dream-bg dark:text-gray-200">
          {buildSchedulerTriggerSummary(t, profile.trigger_type, profile.trigger_config)}
        </p>
        <p>{t('scheduler.task_count', { count: taskCount })}</p>
        <p>{buildSchedulerLastRunLabel(t, profile.last_run, (v) => formatDate(v, timezone, locale))}</p>
      </div>
    </div>
  )
}

'use client'

/**
 * EN: Live tail preview panel and runtime rotation settings modal for administrator system logs.
 * JA: 管理者向けシステムログの末尾ライブプレビューパネルおよびローテーション設定モーダル。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { Download, FileText, RefreshCw, SlidersHorizontal, X } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import {
  adminLogsApi,
  type AdminLogFileItem,
  type AdminLogSettings,
  type AdminLogTailResponse,
} from '@/lib/api'
import {
  CONSOLE_HEADER_BG_CLS,
  CONSOLE_VIEWPORT_BG_CLS,
  getLogLineColorClass,
} from '@/lib/logClassifier'
import { cn, formatBytes } from '@/lib/utils'

const TAIL_LINE_OPTIONS = [100, 200, 500] as const
const LOG_LEVEL_OPTIONS = ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL'] as const

interface AdminLogPreviewPanelProps {
  selectedFile: AdminLogFileItem | null
  tailData: AdminLogTailResponse | null
  loading: boolean
  lineLimit: number
  downloadingFile: string | null
  onLineLimitChange: (lines: number) => void
  onRefresh: () => void
  onDownload: (filename: string) => void
}

export default function AdminLogPreviewPanel({
  selectedFile,
  tailData,
  loading,
  lineLimit,
  downloadingFile,
  onLineLimitChange,
  onRefresh,
  onDownload,
}: AdminLogPreviewPanelProps) {
  const { t } = useI18n()

  return (
    <section className="card-puffy overflow-hidden">
      <div className={cn('flex flex-wrap items-center justify-between gap-3 px-4 py-3', CONSOLE_HEADER_BG_CLS)}>
        <div className="min-w-0 flex items-center gap-2">
          <FileText size={16} className="shrink-0 text-pastel-blue-dark dark:text-pastel-blue" />
          <div className="min-w-0">
            <h2 className="truncate text-sm font-black text-gray-800 dark:text-white">
              {selectedFile ? selectedFile.filename : t('admin_logs.preview_title')}
            </h2>
            {tailData && (
              <p className="text-[11px] font-semibold text-gray-500 dark:text-gray-300">
                {t('admin_logs.line_count', { count: tailData.line_count })} · {formatBytes(tailData.size_bytes)}
              </p>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
            <span>{t('admin_logs.preview_lines')}</span>
            <select
              value={lineLimit}
              disabled={!selectedFile || loading}
              onChange={(e) => onLineLimitChange(Number(e.target.value))}
              className="rounded-xl border-2 border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 focus:outline-none disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            >
              {TAIL_LINE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            disabled={!selectedFile || loading}
            onClick={onRefresh}
            className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            <span>{t('admin_logs.refresh')}</span>
          </button>

          {selectedFile && (
            <button
              type="button"
              disabled={downloadingFile === selectedFile.filename}
              onClick={() => onDownload(selectedFile.filename)}
              className="btn-puffy-pink inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-40"
            >
              <Download size={13} />
              <span>{t('admin_logs.download_btn')}</span>
            </button>
          )}
        </div>
      </div>

      <div className={cn('h-[420px] overflow-auto p-3 font-mono text-xs leading-5', CONSOLE_VIEWPORT_BG_CLS)}>
        {!selectedFile ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_select')}
          </div>
        ) : loading ? (
          <div className="flex h-full items-center justify-center">
            <LoadingSpinner />
          </div>
        ) : !tailData || tailData.lines.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm font-semibold text-gray-400 dark:text-gray-400">
            {t('admin_logs.preview_empty')}
          </div>
        ) : (
          <div className="space-y-0.5">
            {tailData.lines.map((line, index) => (
              <div
                key={`${index}-${line.slice(0, 24)}`}
                className="flex gap-3 rounded-lg px-2 py-0.5 hover:bg-pastel-blue/10 dark:hover:bg-white/5"
              >
                <span className="w-10 shrink-0 select-none text-right text-[11px] text-gray-400 dark:text-gray-500">
                  {index + 1}
                </span>
                <span className={cn('whitespace-pre-wrap break-all', getLogLineColorClass(line))}>
                  {line}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}

interface AdminLogSettingsModalProps {
  initialSettings: AdminLogSettings
  onClose: () => void
  onSaved: (updated: AdminLogSettings) => void
}

export function AdminLogSettingsModal({
  initialSettings,
  onClose,
  onSaved,
}: AdminLogSettingsModalProps) {
  const { t } = useI18n()
  const [logLevel, setLogLevel] = useState(initialSettings.log_level || 'INFO')
  const [retentionDays, setRetentionDays] = useState(String(initialSettings.log_retention_days))
  const [maxBytes, setMaxBytes] = useState(String(initialSettings.log_max_bytes))
  const [saving, setSaving] = useState(false)

  const parsedRetention = Number(retentionDays)
  const parsedMaxBytes = Number(maxBytes)
  const isFormValid =
    Number.isInteger(parsedRetention) &&
    parsedRetention >= 0 &&
    parsedRetention <= 3650 &&
    Number.isInteger(parsedMaxBytes) &&
    (parsedMaxBytes === 0 || (parsedMaxBytes >= 1024 && parsedMaxBytes <= 1073741824))

  async function handleSave() {
    if (!isFormValid) return
    setSaving(true)
    try {
      const res = await adminLogsApi.updateSettings({
        log_level: logLevel,
        log_retention_days: parsedRetention,
        log_max_bytes: parsedMaxBytes,
      })
      toast.success(t('admin_logs.settings_saved'))
      onSaved(res.data)
      onClose()
    } catch {
      toast.error(t('admin_logs.settings_save_failed'))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md space-y-4 p-6"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SlidersHorizontal size={18} className="text-pastel-blue-dark dark:text-pastel-blue" />
            <h3 className="text-base font-black text-gray-800 dark:text-white">
              {t('admin_logs.settings_title')}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
          >
            <X size={16} />
          </button>
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('admin_logs.log_level')}
          </label>
          <select
            value={logLevel}
            onChange={(e) => setLogLevel(e.target.value)}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-bold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            {LOG_LEVEL_OPTIONS.map((lvl) => (
              <option key={lvl} value={lvl}>
                {lvl}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('admin_logs.retention_days')}
          </label>
          <input
            type="number"
            min={0}
            max={3650}
            value={retentionDays}
            onChange={(e) => setRetentionDays(e.target.value)}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
        </div>

        <div className="space-y-1">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('admin_logs.max_bytes')}
          </label>
          <input
            type="number"
            min={0}
            max={1073741824}
            step={1024}
            value={maxBytes}
            onChange={(e) => setMaxBytes(e.target.value)}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          <p className="text-[11px] text-gray-400 dark:text-gray-400">
            {t('admin_logs.max_bytes_hint')}
          </p>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            disabled={saving || !isFormValid}
            onClick={handleSave}
            className="btn-puffy px-5 py-2 text-xs font-bold text-gray-800 disabled:opacity-40"
          >
            {t('common.save')}
          </button>
        </div>
      </motion.div>
    </div>
  )
}

'use client'

/**
 * EN: Runtime logging policy and retention configuration modal for system logs.
 * JA: 管理者向けシステムログレベルおよび保持日数・ローテーション容量設定モーダル。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { SlidersHorizontal, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { adminLogsApi, type AdminLogSettings } from '@/lib/api'

const LOG_LEVEL_OPTIONS = ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL'] as const

interface AdminLogSettingsModalProps {
  initialSettings: AdminLogSettings
  onClose: () => void
  onSaved: (updated: AdminLogSettings) => void
}

/**
 * EN: Modal dialog allowing administrators to configure runtime log level, retention days, and max file bytes.
 * JA: ランタイムログレベル、アーカイブ保持日数、および最大ログファイルサイズを変更・保存するモーダルダイアログ。
 */
export default function AdminLogSettingsModal({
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
            <SlidersHorizontal size={18} className="text-blue-500 dark:text-dream-neon-blue" />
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

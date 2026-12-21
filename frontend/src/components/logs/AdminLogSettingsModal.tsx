'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Runtime logging policy and retention configuration modal for system logs.
 * JA: 管理者向けシステムログレベルおよび保持日数・ローテーション容量設定モーダル。
 */

import { useState } from 'react'
import { motion } from 'framer-motion'
import { SlidersHorizontal, X } from 'lucide-react'
import toast from 'react-hot-toast'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { adminLogsApi, type AdminLogSettings } from '@/lib/api'
import { formatBytes } from '@/lib/utils'

const LOG_LEVEL_OPTIONS = ['DEBUG', 'INFO', 'WARN', 'ERROR', 'FATAL'] as const
const MAX_SIZE_PRESETS_MB = [0, 5, 10, 25, 50, 100] as const
const RETENTION_DAY_PRESETS = [0, 7, 14, 30, 90, 365] as const

interface AdminLogSettingsModalProps {
  initialSettings: AdminLogSettings
  onClose: () => void
  onSaved: (updated: AdminLogSettings) => void
}

function bytesToMbInput(bytes: number): string {
  if (!bytes || bytes <= 0) return '0'
  const mb = bytes / (1024 * 1024)
  return Number.isInteger(mb) ? String(mb) : mb.toFixed(2)
}

/**
 * EN: Modal dialog allowing administrators to configure runtime log level, retention days, and MB rotation size.
 * JA: ランタイムログレベル、アーカイブ保持日数、および MB 単位のローテーション上限サイズを変更・保存するモーダルダイアログ。
 */
export default function AdminLogSettingsModal({
  initialSettings,
  onClose,
  onSaved,
}: AdminLogSettingsModalProps) {
  const { t } = useI18n()
  const [logLevel, setLogLevel] = useState(initialSettings.log_level || 'INFO')
  const [retentionDays, setRetentionDays] = useState(String(initialSettings.log_retention_days))
  const [maxMb, setMaxMb] = useState(bytesToMbInput(initialSettings.log_max_bytes))
  const [saving, setSaving] = useState(false)

  const parsedRetention = Number(retentionDays)
  const parsedMaxMb = Number(maxMb)
  const parsedMaxBytes = Number.isFinite(parsedMaxMb)
    ? (parsedMaxMb === 0 ? 0 : Math.round(parsedMaxMb * 1024 * 1024))
    : -1
  const isFormValid =
    Number.isInteger(parsedRetention) &&
    parsedRetention >= 0 &&
    parsedRetention <= 3650 &&
    Number.isFinite(parsedMaxMb) &&
    (parsedMaxMb === 0 || (parsedMaxBytes >= 1024 && parsedMaxBytes <= 1073741824))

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
          <label className="flex items-center gap-1.5 text-xs font-bold text-gray-500 dark:text-gray-300">
            <span>{t('admin_logs.log_level')}</span>
            <Tooltip variant="warning" text={t('admin_logs.tip_log_level_debug')} />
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

        <div className="space-y-2">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('admin_logs.retention_days')}
          </label>
          <div className="flex flex-wrap gap-1.5">
            {RETENTION_DAY_PRESETS.map((preset) => {
              const active = Number(retentionDays) === preset
              return (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setRetentionDays(String(preset))}
                  className={`rounded-xl border px-2.5 py-1 text-[11px] font-bold transition-colors ${
                    active
                      ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                      : 'border-pastel-blue/30 bg-white text-gray-600 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                  }`}
                >
                  {preset === 0 ? t('admin_logs.retention_unlimited') : t('admin_logs.retention_days_chip', { days: preset })}
                </button>
              )
            })}
          </div>
          <input
            type="number"
            min={0}
            max={3650}
            value={retentionDays}
            onChange={(e) => setRetentionDays(e.target.value)}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-bold text-gray-500 dark:text-gray-300">
            {t('admin_logs.max_size_mb')}
          </label>
          <div className="flex flex-wrap gap-1.5">
            {MAX_SIZE_PRESETS_MB.map((preset) => {
              const active = Number(maxMb) === preset
              return (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setMaxMb(String(preset))}
                  className={`rounded-xl border px-2.5 py-1 text-[11px] font-bold transition-colors ${
                    active
                      ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                      : 'border-pastel-blue/30 bg-white text-gray-600 hover:bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                  }`}
                >
                  {preset === 0 ? t('admin_logs.size_unlimited') : `${preset} MB`}
                </button>
              )
            })}
          </div>
          <input
            type="number"
            min={0}
            max={1024}
            step="0.5"
            value={maxMb}
            onChange={(e) => setMaxMb(e.target.value)}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          <p className="text-[11px] text-gray-400 dark:text-gray-400">
            {t('admin_logs.max_bytes_hint')} ({parsedMaxBytes >= 0 ? formatBytes(parsedMaxBytes) : '-'})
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

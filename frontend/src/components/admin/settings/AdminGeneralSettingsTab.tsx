'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: General tab for Admin Settings covering language selection, language packs, timezone, and runtime defaults.
 * JA: 管理者設定の「基本」タブ（言語・言語パック・タイムゾーン・バックアップ/メトリクス基本設定）。
 */

import { AnimatePresence, motion } from 'framer-motion'
import { Check, Clock, Globe, RefreshCw } from 'lucide-react'

import LanguageSelector from '@/components/LanguageSelector'
import TimezonePicker from '@/components/TimezonePicker'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { AdminSettingsValues } from '@/hooks/useAdminSettings'

interface Props {
  canWriteSettings: boolean
  settings: AdminSettingsValues
  onChangeField: (key: keyof AdminSettingsValues, val: string) => void
  pendingLang: string | null
  appliedLang: string
  langApplying: boolean
  onSelectLang: (code: string) => void
  onApplyLang: () => Promise<void>
  languageFiles: Array<{ code: string; label: string; is_standard?: boolean }>
  languageBusy: boolean
  onUploadLanguage: (file?: File) => Promise<void>
  onDownloadLanguage: (code: string) => Promise<void>
  onRequestDeleteLanguage: (code: string) => void
}

export default function AdminGeneralSettingsTab({
  canWriteSettings,
  settings,
  onChangeField,
  pendingLang,
  appliedLang,
  langApplying,
  onSelectLang,
  onApplyLang,
  languageFiles,
  languageBusy,
  onUploadLanguage,
  onDownloadLanguage,
  onRequestDeleteLanguage,
}: Props) {
  const { t, availableLanguages } = useI18n()
  const selectedLangCode = pendingLang ?? settings.language
  const hasPending = pendingLang !== null && pendingLang !== appliedLang

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <div className="card-puffy min-w-0 p-6">
        <div className="mb-1 flex items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <Globe size={22} className="text-pastel-pink" />
            {t('settings.language_section')}
          </h2>
          {hasPending && (
            <span className="rounded-full bg-pastel-pink/25 px-2.5 py-0.5 text-xs font-bold text-pink-600 dark:text-pink-300">
              {t('settings.language_pending')}
            </span>
          )}
        </div>
        <p className="mb-4 text-sm text-gray-500 dark:text-gray-400">{t('settings.language_desc')}</p>

        <LanguageSelector
          value={selectedLangCode}
          onChange={onSelectLang}
          fullWidth
          disabled={!canWriteSettings}
        />

        <AnimatePresence>
          {canWriteSettings && (hasPending || settings.language !== appliedLang) && (
            <motion.div
              initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}
              className="overflow-hidden"
            >
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-pastel-pink/25 bg-pastel-pink/10 p-3 dark:border-dream-border dark:bg-dream-bg/60">
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  {t('settings.language_label')}:{' '}
                  <span className="font-mono font-bold text-gray-700 dark:text-white">{selectedLangCode}</span>
                </p>
                <button
                  type="button" onClick={() => void onApplyLang()} disabled={langApplying || !canWriteSettings}
                  className="btn-puffy flex items-center gap-1.5 rounded-2xl px-4 py-2 text-xs font-bold text-gray-700 disabled:opacity-50"
                >
                  {langApplying
                    ? <><RefreshCw size={11} className="animate-spin" /> {t('settings.applying_lang_btn')}</>
                    : <><Check size={11} /> {t('settings.apply_lang_btn')}</>}
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        <p className="mt-2 text-right text-xs text-gray-400 dark:text-gray-400">
          {t('common.supported_count', { count: availableLanguages.length })}
        </p>
      </div>

      <div className="card-puffy min-w-0 p-6">
        <h2 className="mb-1 flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
          <Clock size={22} className="text-pastel-blue" />
          {t('settings.timezone_section')}
        </h2>
        <p className="mb-4 text-sm text-gray-500 dark:text-gray-400">{t('settings.timezone_desc')}</p>
        <TimezonePicker
          value={settings.timezone}
          onChange={(iana) => onChangeField('timezone', iana)}
          showFollowsGlobalHint={false}
          disabled={!canWriteSettings}
        />
      </div>

      <div className="card-puffy min-w-0 p-6">
        <h2 className="mb-1 text-xl font-black text-gray-800 dark:text-white">{t('common.language_file')}</h2>
        <p className="mb-4 text-sm text-gray-500 dark:text-gray-400">{t('common.language_file_desc')}</p>
        {canWriteSettings && (
          <label className="btn-puffy inline-flex cursor-pointer items-center px-4 py-2 text-sm font-bold text-gray-800">
            {t('common.upload')}
            <input
              type="file" accept=".json,application/json" className="hidden" disabled={languageBusy}
              onChange={(e) => { void onUploadLanguage(e.target.files?.[0]); e.currentTarget.value = '' }}
            />
          </label>
        )}
        <div className="mt-4 space-y-2">
          {languageFiles.map((file) => (
            <div key={file.code} className="flex items-center gap-2 rounded-xl bg-pastel-blue/10 p-3 dark:bg-dream-bg/60">
              <span className="min-w-0 flex-1 truncate font-mono text-sm text-gray-700 dark:text-gray-200">{file.code}</span>
              <button type="button" onClick={() => void onDownloadLanguage(file.code)} className="text-xs font-bold text-gray-700 hover:underline dark:text-gray-200">
                {t('common.download')}
              </button>
              {canWriteSettings && !file.is_standard && (
                <button type="button" disabled={languageBusy} onClick={() => onRequestDeleteLanguage(file.code)} className="text-xs font-bold text-red-500 hover:underline disabled:opacity-50 dark:text-red-300">
                  {t('common.delete')}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="card-puffy min-w-0 p-6">
        <h2 className="mb-4 flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
          <Clock size={22} className="text-pastel-blue" />
          {t('settings.backup_metrics_section')}
        </h2>
        <div className="space-y-4">
          <div>
            <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
              <span>{t('settings.backup_max_count')}</span>
              <Tooltip text={t('settings.tip_backup_max_count')} />
            </label>
            <input
              type="number" value={settings.backup_max_count} disabled={!canWriteSettings} min={1} max={1000}
              onChange={(e) => onChangeField('backup_max_count', e.target.value)}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
              <span>{t('settings.metrics_interval')}</span>
              <Tooltip text={t('settings.tip_metrics_interval')} />
            </label>
            <input
              type="number" value={settings.metrics_interval_seconds} disabled={!canWriteSettings} min={5} max={3600}
              onChange={(e) => onChangeField('metrics_interval_seconds', e.target.value)}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-bold text-gray-700 dark:text-white">{t('settings.metrics_player_probe_mode')}</label>
            <select
              value={settings.metrics_player_probe_mode}
              disabled={!canWriteSettings}
              onChange={(e) => onChangeField('metrics_player_probe_mode', e.target.value)}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
            >
              <option value="auto">{t('settings.metrics_player_probe_mode_auto')}</option>
              <option value="log_only">{t('settings.metrics_player_probe_mode_log_only')}</option>
              <option value="console_list">{t('settings.metrics_player_probe_mode_console_list')}</option>
            </select>
            <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{t('settings.metrics_player_probe_mode_hint')}</p>
          </div>
          <div>
            <label className="mb-1 block text-sm font-bold text-gray-700 dark:text-white">{t('settings.metrics_console_probe_interval')}</label>
            <input
              type="number" value={settings.metrics_console_probe_interval_seconds} disabled={!canWriteSettings} min={10} max={3600}
              onChange={(e) => onChangeField('metrics_console_probe_interval_seconds', e.target.value)}
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-white"
            />
            <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">{t('settings.metrics_console_probe_interval_hint')}</p>
          </div>
          <div className="flex items-center gap-3">
            <input
              type="checkbox" id="auto-restart" disabled={!canWriteSettings}
              checked={settings.auto_restart_on_crash === 'true'}
              onChange={(e) => onChangeField('auto_restart_on_crash', e.target.checked ? 'true' : 'false')}
              className="h-4 w-4 accent-blue-400 disabled:opacity-50"
            />
            <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">{t('settings.auto_restart')}</label>
            <Tooltip text={t('settings.tip_auto_restart')} />
          </div>
        </div>
      </div>
    </div>
  )
}

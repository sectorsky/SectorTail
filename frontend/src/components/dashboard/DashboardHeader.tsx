'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dashboard top action bar supporting manual refresh, edit mode toggling, presets, and layout saving.
 * JA: 手動更新、編集モード切替、プリセット適用、および配置保存・リセットを提供するダッシュボードヘッダー。
 */

import { motion } from 'framer-motion'
import { Check, RefreshCw, RotateCcw, SlidersHorizontal, X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { langToBcp47 } from '@/lib/utils'
import { DASHBOARD_REFRESH_INTERVALS, type DashboardRefreshInterval } from '@/hooks/useDashboard'
import { DashboardPresetId } from '@/types'

interface DashboardHeaderProps {
  lastUpdatedAt: number | null
  refreshing: boolean
  refreshIntervalSec: DashboardRefreshInterval
  isEditing: boolean
  savingLayout: boolean
  presets: DashboardPresetId[]
  onRefresh: () => void
  onChangeRefreshInterval: (sec: DashboardRefreshInterval) => void
  onStartEditing: () => void
  onCancelEditing: () => void
  onSaveLayout: () => void
  onApplyPreset: (preset: DashboardPresetId) => void
}

/**
 * EN: Render dashboard refresh status, edit-mode preset selector, and layout confirmation controls.
 * JA: 更新日時表示、プリセット選択バー、およびレイアウト編集・保存コントロールを描画する。
 */
export default function DashboardHeader({
  lastUpdatedAt,
  refreshing,
  refreshIntervalSec,
  isEditing,
  savingLayout,
  presets,
  onRefresh,
  onChangeRefreshInterval,
  onStartEditing,
  onCancelEditing,
  onSaveLayout,
  onApplyPreset,
}: DashboardHeaderProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const timeLabel = lastUpdatedAt ? formatEpochInTz(lastUpdatedAt, timezone, locale, false) : '—'

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
          {t('dashboard.last_updated', { time: timeLabel })}
        </p>

        <div className="flex items-center gap-2 flex-wrap">
          {isEditing ? (
            <>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={() => onApplyPreset('cockpit')}
                disabled={savingLayout}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-2xl border-2 border-pastel-purple/50 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-200 font-bold text-xs sm:text-sm hover:bg-pastel-purple/15 shadow-sm transition-colors disabled:opacity-50"
              >
                <RotateCcw size={14} /> {t('dashboard.edit_reset')}
              </motion.button>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={onCancelEditing}
                disabled={savingLayout}
                className="flex items-center gap-1.5 px-4 py-2 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-xs sm:text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors disabled:opacity-50"
              >
                <X size={15} /> {t('dashboard.edit_cancel')}
              </motion.button>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={onSaveLayout}
                disabled={savingLayout}
                className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-green text-gray-800 font-bold text-xs sm:text-sm disabled:opacity-50"
              >
                <Check size={15} />
                {savingLayout ? t('dashboard.edit_saving') : t('dashboard.edit_save')}
              </motion.button>
            </>
          ) : (
            <>
              <select
                value={refreshIntervalSec}
                onChange={(e) => onChangeRefreshInterval(Number(e.target.value) as DashboardRefreshInterval)}
                aria-label={t('dashboard.refresh_interval_label')}
                className="rounded-xl border border-pastel-blue/30 bg-white px-2.5 py-2 text-xs font-bold text-gray-600 shadow-sm outline-none dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
              >
                {DASHBOARD_REFRESH_INTERVALS.map((sec) => (
                  <option key={sec} value={sec}>
                    {sec === 0 ? t('dashboard.refresh_off') : t('dashboard.refresh_seconds', { sec })}
                  </option>
                ))}
              </select>
              <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                type="button"
                onClick={onRefresh}
                disabled={refreshing}
                title={t('dashboard.refresh')}
                aria-label={t('dashboard.refresh')}
                className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm disabled:opacity-50"
              >
                <RefreshCw
                  size={16}
                  className={`text-gray-500 dark:text-gray-300 ${refreshing ? 'animate-spin' : ''}`}
                />
              </motion.button>
              <motion.button
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={onStartEditing}
                className="flex items-center gap-2 px-4 py-2 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-200 font-bold text-xs sm:text-sm hover:bg-pastel-blue/10 shadow-sm transition-colors"
              >
                <SlidersHorizontal size={15} /> {t('dashboard.edit_mode')}
              </motion.button>
            </>
          )}
        </div>
      </div>

      {isEditing && (
        <div className="card-puffy p-4 space-y-3 border-pastel-blue/60 dark:border-dream-neon-blue/40">
          <div className="flex items-center gap-2 text-xs sm:text-sm font-semibold text-gray-700 dark:text-gray-200">
            <SlidersHorizontal size={15} className="text-gray-500 dark:text-dream-neon-blue shrink-0" />
            <span>{t('dashboard.edit_hint')}</span>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs font-extrabold text-gray-500 dark:text-gray-400">
              {t('dashboard.presets_label')}:
            </span>
            {presets.map((presetId) => (
              <button
                key={presetId}
                type="button"
                onClick={() => onApplyPreset(presetId)}
                disabled={savingLayout}
                className="px-3 py-1.5 rounded-xl text-xs font-bold bg-pastel-blue/25 dark:bg-dream-bg/70 text-gray-700 dark:text-gray-200 border border-pastel-blue/40 dark:border-dream-border hover:bg-pastel-blue/40 dark:hover:bg-dream-surface transition-colors disabled:opacity-50"
              >
                {t(`dashboard.preset_${presetId}`)}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

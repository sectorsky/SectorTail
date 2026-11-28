'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Explicit restore mode selector (overwrite vs clean wipe) and pre-restore safety backup options.
 * JA: リストア時の展開方式（上書き vs クリーン復元）2 択および復元前セーフティバックアップ設定パネル。
 */

import { AlertTriangle, ShieldCheck } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

interface Props {
  overwrite: boolean
  onChangeOverwrite: (val: boolean) => void
  createSafetyBackup: boolean
  onChangeCreateSafetyBackup: (val: boolean) => void
  autoStop: boolean
  onChangeAutoStop: (val: boolean) => void
  force: boolean
  onChangeForce: (val: boolean) => void
}

/**
 * EN: Render 2-choice overwrite/clean restore radio cards and safety backup toggle cleanly.
 * JA: 上書き復元とクリーン復元の明確な 2 択ラジオカードおよび復元前安全バックアップスイッチを描画する。
 */
export default function RestoreModeOptions({
  overwrite,
  onChangeOverwrite,
  createSafetyBackup,
  onChangeCreateSafetyBackup,
  autoStop,
  onChangeAutoStop,
  force,
  onChangeForce,
}: Props) {
  const { t } = useI18n()

  return (
    <div className="space-y-3 bg-red-50/70 dark:bg-red-900/15 p-4 rounded-2xl border border-red-200/80 dark:border-red-900/40">
      <h3 className="text-sm font-bold text-red-600 dark:text-red-400 flex items-center gap-1.5">
        <AlertTriangle size={16} />
        <span>{t('backup.restore_options')}</span>
      </h3>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
        <label
          className={`flex items-start gap-2.5 p-3 rounded-2xl border-2 cursor-pointer transition-all ${
            overwrite
              ? 'border-pastel-blue dark:border-dream-neon-blue bg-white dark:bg-dream-surface shadow-sm'
              : 'border-pastel-blue/25 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 opacity-80'
          }`}
        >
          <input
            type="radio"
            name="restore-mode"
            checked={overwrite}
            onChange={() => onChangeOverwrite(true)}
            className="mt-1 accent-blue-500"
          />
          <span className="text-xs leading-snug">
            <span className="block font-black text-gray-800 dark:text-white">
              {t('backup.restore_mode_overwrite')}
            </span>
            <span className="block text-[11px] text-gray-500 dark:text-gray-300 mt-0.5">
              {t('backup.restore_mode_overwrite_desc')}
            </span>
          </span>
        </label>

        <label
          className={`flex items-start gap-2.5 p-3 rounded-2xl border-2 cursor-pointer transition-all ${
            !overwrite
              ? 'border-red-400 dark:border-red-500 bg-white dark:bg-dream-surface shadow-sm'
              : 'border-red-200/50 dark:border-dream-border bg-white/60 dark:bg-dream-bg/40 opacity-80'
          }`}
        >
          <input
            type="radio"
            name="restore-mode"
            checked={!overwrite}
            onChange={() => onChangeOverwrite(false)}
            className="mt-1 accent-red-500"
          />
          <span className="text-xs leading-snug">
            <span className="block font-black text-red-600 dark:text-red-300">
              {t('backup.restore_mode_clean')}
            </span>
            <span className="block text-[11px] text-gray-500 dark:text-gray-300 mt-0.5">
              {t('backup.restore_mode_clean_desc')}
            </span>
          </span>
        </label>
      </div>

      <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-emerald-300/60 dark:border-emerald-700/40 bg-emerald-50/70 dark:bg-emerald-900/20 cursor-pointer">
        <input
          type="checkbox"
          checked={createSafetyBackup}
          onChange={(e) => onChangeCreateSafetyBackup(e.target.checked)}
          className="w-4 h-4 mt-0.5 accent-emerald-500"
        />
        <span className="text-xs leading-snug">
          <span className="font-black text-emerald-700 dark:text-emerald-300 flex items-center gap-1">
            <ShieldCheck size={14} />
            <span>{t('backup.opt_create_safety_backup')}</span>
          </span>
          <span className="block text-[11px] text-gray-600 dark:text-gray-300 mt-0.5">
            {t('backup.opt_create_safety_backup_desc')}
          </span>
        </span>
      </label>

      <div className="space-y-2 pt-1">
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={autoStop}
            onChange={(e) => onChangeAutoStop(e.target.checked)}
            className="w-4 h-4 accent-red-500"
          />
          <span className="text-sm text-gray-700 dark:text-gray-300">{t('backup.opt_auto_stop')}</span>
        </label>
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={force}
            onChange={(e) => onChangeForce(e.target.checked)}
            className="w-4 h-4 accent-red-500"
          />
          <span className="text-sm text-red-600 dark:text-red-400 font-bold">{t('backup.opt_force')}</span>
        </label>
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server lifecycle configuration card managing system boot auto-start and crash recovery watchdog options.
 * JA: システム起動時自動起動およびクラッシュ復旧ウォッチドッグ設定を管理するライフサイクル設定カード。
 */

import React from 'react'
import { Activity } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  autoStartOnBoot: boolean
  autoRestartOnCrash: boolean
  maxCrashRestarts: number
  crashRestartDelaySec: number
  onChangeAutoStartOnBoot: (val: boolean) => void
  onChangeAutoRestartOnCrash: (val: boolean) => void
  onChangeMaxCrashRestarts: (val: number) => void
  onChangeCrashRestartDelaySec: (val: number) => void
  disabled?: boolean
}

export default function ServerLifecycleSettingsCard({
  autoStartOnBoot,
  autoRestartOnCrash,
  maxCrashRestarts,
  crashRestartDelaySec,
  onChangeAutoStartOnBoot,
  onChangeAutoRestartOnCrash,
  onChangeMaxCrashRestarts,
  onChangeCrashRestartDelaySec,
  disabled = false,
}: Props) {
  const { t } = useI18n()

  const inputCls =
    'w-full px-4 py-2 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white text-sm disabled:opacity-60'

  return (
    <div className="card-puffy p-6 space-y-5">
      <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
        <Activity size={20} className="text-pastel-blue" />
        {t('server_settings.lifecycle_title')}
      </h2>

      {/* EN: Boot-time auto-start switch option. / JA: システム起動時の自動起動トグル設定。 */}
      <div className="space-y-1.5 border-b border-pastel-blue/20 dark:border-dream-border/50 pb-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <label
              htmlFor="auto-start-on-boot"
              className="text-sm font-bold text-gray-800 dark:text-white cursor-pointer"
            >
              {t('server_settings.auto_start_on_boot')}
            </label>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
              {t('server_settings.auto_start_on_boot_desc')}
            </p>
          </div>
          <input
            type="checkbox"
            id="auto-start-on-boot"
            checked={autoStartOnBoot}
            onChange={(e) => onChangeAutoStartOnBoot(e.target.checked)}
            disabled={disabled}
            className="w-5 h-5 shrink-0 accent-blue-500 rounded cursor-pointer disabled:opacity-50"
          />
        </div>
      </div>

      {/* EN: Crash auto-restart watchdog toggle and conditional limits. / JA: クラッシュ時自動再起動ウォッチドッグおよび上限設定。 */}
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <label
              htmlFor="auto-restart-on-crash"
              className="text-sm font-bold text-gray-800 dark:text-white cursor-pointer"
            >
              {t('server_settings.auto_restart_on_crash')}
            </label>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
              {t('server_settings.auto_restart_on_crash_desc')}
            </p>
          </div>
          <input
            type="checkbox"
            id="auto-restart-on-crash"
            checked={autoRestartOnCrash}
            onChange={(e) => onChangeAutoRestartOnCrash(e.target.checked)}
            disabled={disabled}
            className="w-5 h-5 shrink-0 accent-blue-500 rounded cursor-pointer disabled:opacity-50"
          />
        </div>

        {autoRestartOnCrash && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pl-3 border-l-2 border-pastel-blue/40 dark:border-dream-border">
            <div>
              <label
                htmlFor="max-crash-restarts"
                className="block text-xs font-bold text-gray-700 dark:text-gray-200 mb-1"
              >
                {t('server_settings.max_crash_restarts')}
              </label>
              <input
                id="max-crash-restarts"
                type="number"
                min={1}
                max={10}
                value={maxCrashRestarts}
                onChange={(e) => {
                  const val = parseInt(e.target.value, 10)
                  if (!Number.isNaN(val)) onChangeMaxCrashRestarts(val)
                }}
                disabled={disabled}
                className={inputCls}
              />
              <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
                {t('server_settings.max_crash_restarts_hint')}
              </p>
            </div>

            <div>
              <label
                htmlFor="crash-restart-delay-sec"
                className="block text-xs font-bold text-gray-700 dark:text-gray-200 mb-1"
              >
                {t('server_settings.crash_restart_delay_sec')}
              </label>
              <input
                id="crash-restart-delay-sec"
                type="number"
                min={3}
                max={300}
                value={crashRestartDelaySec}
                onChange={(e) => {
                  const val = parseInt(e.target.value, 10)
                  if (!Number.isNaN(val)) onChangeCrashRestartDelaySec(val)
                }}
                disabled={disabled}
                className={inputCls}
              />
              <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
                {t('server_settings.crash_restart_delay_sec_hint')}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

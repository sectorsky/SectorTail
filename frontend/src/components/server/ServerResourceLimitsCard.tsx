'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Controlled process hard resource limits card synced with the Runtime settings tab form.
 * JA: 起動・リソースタブの統一フォーム状態と同期するハードリソース制限（RSSメモリ・CPU上限）カード。
 */

import { Cpu, ShieldAlert } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { SETTINGS_INPUT_CLS } from '@/lib/serverSettings'

interface Props {
  memoryMaxMb: string
  cpuQuotaPercent: string
  cpuQuotaMode?: string | null
  hostMemoryTotalMb?: number | null
  recommendedRssMb?: number | null
  disabled?: boolean
  onChangeMemoryMaxMb: (value: string) => void
  onChangeCpuQuotaPercent: (value: string) => void
}

export default function ServerResourceLimitsCard({
  memoryMaxMb,
  cpuQuotaPercent,
  cpuQuotaMode = null,
  hostMemoryTotalMb = null,
  recommendedRssMb = null,
  disabled = false,
  onChangeMemoryMaxMb,
  onChangeCpuQuotaPercent,
}: Props) {
  const { t } = useI18n()
  const isHardCap = cpuQuotaMode === 'os_hard_cap'

  return (
    <div className="space-y-4 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-4 sm:p-5 dark:border-dream-border dark:bg-dream-bg/40">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-black text-gray-800 dark:text-white">
            <Cpu size={18} className="text-pastel-blue" />
            {t('resource_limits.title')}
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
            {t('resource_limits.subtitle')}
          </p>
        </div>

        {cpuQuotaMode && (
          <div className="flex flex-col items-end gap-1">
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold border shadow-soft ${
                isHardCap
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-900/30 dark:text-emerald-300 dark:border-emerald-700/50'
                  : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-900/30 dark:text-amber-300 dark:border-amber-700/50'
              }`}
              title={
                isHardCap
                  ? t('resource_limits.mode_os_hard_cap_desc')
                  : t('resource_limits.mode_priority_and_watchdog_desc')
              }
            >
              {t('resource_limits.mode_label')}:{' '}
              {isHardCap
                ? t('resource_limits.mode_os_hard_cap')
                : t('resource_limits.mode_priority_and_watchdog')}
            </span>
          </div>
        )}
      </div>

      <div className="flex items-start gap-2.5 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/10 p-3 text-xs text-gray-600 dark:border-dream-border dark:bg-dream-bg/60 dark:text-gray-300">
        <ShieldAlert size={16} className="text-pastel-blue shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="leading-relaxed">{t('resource_limits.rss_hint')}</p>
          {(hostMemoryTotalMb !== null || recommendedRssMb !== null) && (
            <p className="text-[11px] font-semibold text-gray-500 dark:text-gray-400">
              {hostMemoryTotalMb !== null &&
                `${t('servers.host_ram_label', { gb: (hostMemoryTotalMb / 1024).toFixed(1) })} `}
              {recommendedRssMb !== null &&
                `· ${t('resource_limits.recommended_rss_hint', { mb: recommendedRssMb })}`}
            </p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="text-xs font-bold text-gray-700 dark:text-gray-300 block mb-1">
            {t('resource_limits.rss_limit')}
          </label>
          <input
            type="number"
            min="0"
            step="128"
            value={memoryMaxMb}
            onChange={(e) => onChangeMemoryMaxMb(e.target.value)}
            disabled={disabled}
            placeholder="e.g. 4096 (MB)"
            className={SETTINGS_INPUT_CLS + ' text-sm font-semibold disabled:opacity-60'}
          />
        </div>

        <div>
          <label className="text-xs font-bold text-gray-700 dark:text-gray-300 block mb-1">
            {t('resource_limits.cpu_quota')}
          </label>
          <input
            type="number"
            min="0"
            step="50"
            value={cpuQuotaPercent}
            onChange={(e) => onChangeCpuQuotaPercent(e.target.value)}
            disabled={disabled}
            placeholder="e.g. 200 (%)"
            className={SETTINGS_INPUT_CLS + ' text-sm font-semibold disabled:opacity-60'}
          />
          <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1">
            {t('resource_limits.cpu_quota_hint')}
          </p>
        </div>
      </div>
    </div>
  )
}

'use client'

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
  disabled?: boolean
  onChangeMemoryMaxMb: (value: string) => void
  onChangeCpuQuotaPercent: (value: string) => void
}

export default function ServerResourceLimitsCard({
  memoryMaxMb,
  cpuQuotaPercent,
  disabled = false,
  onChangeMemoryMaxMb,
  onChangeCpuQuotaPercent,
}: Props) {
  const { t } = useI18n()

  return (
    <div className="card-puffy p-6 space-y-5">
      <div>
        <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
          <Cpu size={20} className="text-pastel-blue" />
          {t('resource_limits.title')}
        </h2>
        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
          {t('resource_limits.subtitle')}
        </p>
      </div>

      <div className="flex items-start gap-2.5 p-3 rounded-2xl bg-pastel-blue/10 border border-pastel-blue/20 text-xs text-gray-600 dark:text-gray-300">
        <ShieldAlert size={16} className="text-pastel-blue shrink-0 mt-0.5" />
        <p className="leading-relaxed">{t('resource_limits.rss_hint')}</p>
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

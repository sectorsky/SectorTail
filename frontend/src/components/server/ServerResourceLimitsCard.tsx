'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Upper limits on the memory and CPU the server process may take from this PC.
 * JA: サーバーのプロセスが、この PC のメモリと CPU をどこまで使ってよいかの上限。
 */
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  memoryMaxMb: string
  cpuQuotaPercent: string
  cpuQuotaMode?: string | null
  recommendedRssMb?: number | null
  disabled?: boolean
  onChangeMemoryMaxMb: (value: string) => void
  onChangeCpuQuotaPercent: (value: string) => void
}

export default function ServerResourceLimitsCard({ memoryMaxMb, cpuQuotaPercent, cpuQuotaMode = null, recommendedRssMb = null, disabled = false, onChangeMemoryMaxMb, onChangeCpuQuotaPercent }: Props) {
  const { t } = useI18n()
  const mode = cpuQuotaMode === 'os_hard_cap' ? 'mode_os_hard_cap' : 'mode_priority_and_watchdog'
  return (
    <section className="space-y-3">
      <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('resource_limits.title')}</h3>
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('resource_limits.rss_hint')}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('resource_limits.rss_limit')} hint={recommendedRssMb !== null && t('resource_limits.recommended_rss_hint', { mb: recommendedRssMb })}>
          <input type="number" min="0" step="128" value={memoryMaxMb} onChange={(e) => onChangeMemoryMaxMb(e.target.value)} disabled={disabled} placeholder={t('resource_limits.no_limit')} className={INPUT_CLASS} />
        </Field>
        <Field label={t('resource_limits.cpu_quota')} hint={t('resource_limits.cpu_quota_hint')}>
          <input type="number" min="0" step="50" value={cpuQuotaPercent} onChange={(e) => onChangeCpuQuotaPercent(e.target.value)} disabled={disabled} placeholder={t('resource_limits.no_limit')} className={INPUT_CLASS} />
        </Field>
      </div>
      {cpuQuotaMode && <p className="text-sm text-gray-600 dark:text-gray-300">{t(`resource_limits.${mode}`)}: {t(`resource_limits.${mode}_desc`)}</p>}
    </section>
  )
}

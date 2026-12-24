'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Memory for a new Java server: ready-made sizes first, exact values below, checked against the machine.
 * JA: 新しい Java 版サーバーのメモリ。容量の候補を先に示し、下に細かい指定欄を置いて、端末の容量と照らし合わせる。
 */
import { AlertTriangle } from 'lucide-react'
import { MEMORY_PRESET_TIERS, parseJvmMemoryMb } from '@/components/server/createServerPresets'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'

interface CreateMemoryFieldProps {
  minMemory: string
  maxMemory: string
  hostMemoryTotalMb: number | null
  inputClassName: string
  onChange: (patch: { min_memory?: string; max_memory?: string }) => void
}

export default function CreateMemoryField({ minMemory, maxMemory, hostMemoryTotalMb, inputClassName, onChange }: CreateMemoryFieldProps) {
  const { t } = useI18n()
  const minMb = parseJvmMemoryMb(minMemory)
  const maxMb = parseJvmMemoryMb(maxMemory)
  const hostGb = hostMemoryTotalMb === null ? '' : (hostMemoryTotalMb / 1024).toFixed(1)
  const invalidRange = minMb !== null && maxMb !== null && minMb > maxMb
  const nearHostLimit = hostMemoryTotalMb !== null && maxMb !== null && maxMb > hostMemoryTotalMb * 0.8
  const tier = MEMORY_PRESET_TIERS.find((item) => item.minMemory === minMemory.trim().toUpperCase() && item.maxMemory === maxMemory.trim().toUpperCase())
  const warning = invalidRange ? t('servers.memory_min_gt_max_error') : nearHostLimit ? t('servers.memory_host_limit_warning', { gb: hostGb }) : ''

  return (
    <fieldset className="space-y-2.5">
      <legend className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('servers.memory_section_title')}</legend>
      {hostGb && <p className="text-sm text-gray-600 dark:text-gray-300">{t('servers.host_ram_label', { gb: hostGb })}</p>}
      <SegmentedTabs
        label={t('servers.memory_section_title')}
        value={tier?.id ?? ''}
        onChange={(id) => {
          const next = MEMORY_PRESET_TIERS.find((item) => item.id === id)
          if (next) onChange({ min_memory: next.minMemory, max_memory: next.maxMemory })
        }}
        options={MEMORY_PRESET_TIERS.map((item) => ({ key: item.id, label: item.label }))}
      />
      <div className="grid grid-cols-2 gap-3">
        <label className="block">
          <span className="mb-1 block text-sm font-bold text-gray-600 dark:text-gray-300">{t('servers.min_memory')}</span>
          <input value={minMemory} onChange={(event) => onChange({ min_memory: event.target.value })} placeholder="1G" className={inputClassName} />
        </label>
        <label className="block">
          <span className="mb-1 block text-sm font-bold text-gray-600 dark:text-gray-300">{t('servers.max_memory')}</span>
          <input value={maxMemory} onChange={(event) => onChange({ max_memory: event.target.value })} placeholder="4G" className={inputClassName} />
        </label>
      </div>
      {warning && (
        <p role="alert" className={`flex items-start gap-2 text-sm font-bold ${invalidRange ? 'text-red-600 dark:text-red-300' : 'text-amber-700 dark:text-amber-200'}`}>
          <AlertTriangle size={17} aria-hidden="true" className="mt-0.5 shrink-0" />
          {warning}
        </p>
      )}
    </fieldset>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Memory for the server, picked from common sizes or typed in.
 * JA: サーバーが使うメモリ。よくある大きさから選ぶか、数値で入力する。
 */
import { MEMORY_PRESET_TIERS } from '@/components/server/createServerPresets'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerSettingsForm } from '@/lib/serverSettings'
import { cn } from '@/lib/utils'

interface Props {
  form: ServerSettingsForm
  canUpdateServer: boolean
  memoryRangeInvalid: boolean
  hostMemoryTotalMb: number | null
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
}

export default function RuntimePresetsSection({ form, canUpdateServer, memoryRangeInvalid, hostMemoryTotalMb, onChangeForm }: Props) {
  const { t } = useI18n()
  return (
    <div className="space-y-3">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('server_settings.max_memory')} hint={hostMemoryTotalMb !== null && t('servers.host_ram_label', { gb: (hostMemoryTotalMb / 1024).toFixed(1) })}>
          <input value={form.max_memory} onChange={(e) => onChangeForm({ max_memory: e.target.value })} disabled={!canUpdateServer} placeholder="4G" className={INPUT_CLASS} />
        </Field>
        <Field label={t('server_settings.min_memory')} hint={t('server_settings.min_memory_hint')} error={memoryRangeInvalid && t('servers.memory_min_gt_max_error')}>
          <input value={form.min_memory} onChange={(e) => onChangeForm({ min_memory: e.target.value })} disabled={!canUpdateServer} placeholder="1G" className={INPUT_CLASS} />
        </Field>
      </div>
      <div className="flex flex-wrap gap-2">
        {MEMORY_PRESET_TIERS.map((tier) => {
          const active = form.max_memory.trim().toUpperCase() === tier.maxMemory && form.min_memory.trim().toUpperCase() === tier.minMemory
          return (
            <button
              key={tier.id}
              type="button"
              aria-pressed={active}
              disabled={!canUpdateServer}
              onClick={() => onChangeForm({ min_memory: tier.minMemory, max_memory: tier.maxMemory })}
              className={cn('min-h-10 px-3.5 text-sm disabled:opacity-50', active ? 'btn-puffy' : 'btn-plain')}
            >
              {tier.label}
            </button>
          )
        })}
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Memory quick-pick tiers and JVM GC preset buttons shared inside ServerRuntimeSettingsTab.
 * JA: ServerRuntimeSettingsTab 内で使用するメモリクイック選択および JVM GC プリセット UI セクション。
 */

import { AlertTriangle } from 'lucide-react'

import { MEMORY_PRESET_TIERS } from '@/components/server/createServerPresets'
import { JVM_GC_PRESETS } from '@/components/server/runtimePresets'
import { useI18n } from '@/contexts/I18nContext'
import { ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'

interface Props {
  form: ServerSettingsForm
  canUpdateServer: boolean
  memoryRangeInvalid: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
}

/**
 * EN: Render memory preset pills, min/max inputs, and one-click GC preset selector cards.
 * JA: メモリ容量プリセット、最小/最大入力欄、およびワンクリック GC プリセットカード群を描画する。
 */
export default function RuntimePresetsSection({
  form,
  canUpdateServer,
  memoryRangeInvalid,
  onChangeForm,
}: Props) {
  const { t } = useI18n()
  const matchedGcPresetId =
    JVM_GC_PRESETS.find((p) => p.args.trim() === (form.jvm_args || '').trim())?.id ?? null

  return (
    <>
      <div className="space-y-2.5">
        <div className="flex flex-wrap gap-1.5">
          {MEMORY_PRESET_TIERS.map((tier) => {
            const active =
              form.max_memory.trim().toUpperCase() === tier.maxMemory &&
              form.min_memory.trim().toUpperCase() === tier.minMemory
            return (
              <button
                key={tier.id}
                type="button"
                disabled={!canUpdateServer}
                onClick={() => onChangeForm({ min_memory: tier.minMemory, max_memory: tier.maxMemory })}
                className={`px-3 py-1 rounded-xl text-xs font-bold border transition-all disabled:opacity-50 ${
                  active
                    ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/30 dark:bg-dream-neon-pink/20 text-gray-800 dark:text-white'
                    : 'border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20'
                }`}
              >
                {tier.label}
              </button>
            )
          })}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
              {t('server_settings.max_memory')}
            </label>
            <input
              value={form.max_memory}
              onChange={(e) => onChangeForm({ max_memory: e.target.value })}
              disabled={!canUpdateServer}
              placeholder="4G"
              className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
            />
          </div>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
              {t('server_settings.min_memory')}
            </label>
            <input
              value={form.min_memory}
              onChange={(e) => onChangeForm({ min_memory: e.target.value })}
              disabled={!canUpdateServer}
              placeholder="1G"
              className={SETTINGS_INPUT_CLS + ' font-mono disabled:opacity-60'}
            />
          </div>
        </div>
        {memoryRangeInvalid && (
          <p className="text-xs font-semibold text-red-600 dark:text-red-400 flex items-center gap-1.5">
            <AlertTriangle size={14} />
            <span>{t('servers.memory_min_gt_max_error')}</span>
          </p>
        )}
      </div>

      <div className="space-y-2">
        <label className="block text-sm font-bold text-gray-700 dark:text-white">
          {t('server_settings.gc_presets_label')}
        </label>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
          {JVM_GC_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              disabled={!canUpdateServer}
              onClick={() => onChangeForm({ jvm_args: preset.args })}
              className={`text-left p-3 rounded-2xl border-2 transition-all disabled:opacity-50 ${
                matchedGcPresetId === preset.id
                  ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/20 dark:bg-dream-neon-pink/15'
                  : 'border-pastel-blue/30 dark:border-dream-border bg-white/70 dark:bg-dream-surface/50 hover:border-pastel-blue'
              }`}
            >
              <div className="text-xs font-black text-gray-800 dark:text-white">{t(preset.labelKey)}</div>
              <div className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5 leading-snug">
                {t(preset.descKey)}
              </div>
              {preset.noteKey && (
                <div className="mt-1.5 inline-block rounded-lg bg-pastel-blue/15 px-1.5 py-0.5 text-[10px] font-bold text-gray-600 dark:bg-dream-bg dark:text-dream-neon-blue">
                  {t(preset.noteKey)}
                </div>
              )}
            </button>
          ))}
        </div>
      </div>
    </>
  )
}

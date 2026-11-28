'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Purpose preset bar, memory tier selector with host RAM feedback, and EULA checkbox for server creation.
 * JA: サーバー新規作成モーダル用の用途別プリセットバー、ホスト容量表示付きメモリ選択、および EULA 同意セクション。
 */

import { AlertTriangle, Cpu, Sparkles } from 'lucide-react'

import {
  CREATE_SERVER_PRESETS,
  type CreateServerPreset,
  MEMORY_PRESET_TIERS,
  parseJvmMemoryMb,
  requiresExplicitEula,
} from '@/components/server/createServerPresets'
import { useI18n } from '@/contexts/I18nContext'
import type { CreateServerFormState } from '@/lib/createServerPayload'

interface Props {
  form: CreateServerFormState
  activePresetId: CreateServerPreset['id'] | null
  hostMemoryTotalMb: number | null
  isBedrock: boolean
  isTermux: boolean
  inputClassName: string
  onSelectPreset: (preset: CreateServerPreset) => void
  onChangeMemory: (patch: { min_memory?: string; max_memory?: string }) => void
  onToggleEula: (accepted: boolean) => void
}

/**
 * EN: Render beginner purpose presets at top and essential memory + EULA controls inside basic step.
 * JA: 初心者向け用途別プリセット選択と、必須のメモリ割り当て・EULA 同意コントロールを描画する。
 */
export function CreateServerPresetBar({
  activePresetId,
  isTermux,
  onSelectPreset,
}: {
  activePresetId: CreateServerPreset['id'] | null
  isTermux: boolean
  onSelectPreset: (preset: CreateServerPreset) => void
}) {
  const { t } = useI18n()
  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
        <Sparkles size={14} className="text-pastel-pink dark:text-dream-neon-pink" />
        <span>{t('servers.presets_title')}</span>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {CREATE_SERVER_PRESETS.map((preset) => {
          const disabled = isTermux && preset.serverType === 'bedrock'
          const active = activePresetId === preset.id
          return (
            <button
              key={preset.id}
              type="button"
              disabled={disabled}
              onClick={() => onSelectPreset(preset)}
              className={`text-left p-2.5 rounded-2xl border-2 transition-all disabled:opacity-40 disabled:cursor-not-allowed ${
                active
                  ? 'border-pastel-pink dark:border-dream-neon-pink bg-gradient-to-br from-pastel-blue/25 to-pastel-pink/25 dark:from-dream-neon-blue/15 dark:to-dream-neon-pink/15 shadow-sm'
                  : 'border-pastel-blue/30 dark:border-dream-border bg-white/70 dark:bg-dream-surface/60 hover:border-pastel-blue dark:hover:border-dream-neon-blue'
              }`}
            >
              <div className="text-xs font-extrabold text-gray-800 dark:text-white leading-tight">
                {t(preset.labelKey)}
              </div>
              <div className="text-[11px] text-gray-500 dark:text-gray-400 mt-0.5 leading-snug">
                {t(preset.descKey)}
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}

/**
 * EN: Memory allocation presets with host RAM validation and Minecraft EULA consent checkbox.
 * JA: ホスト物理メモリ検証を伴うメモリ割り当てプリセットおよび Minecraft EULA 同意チェックボックス。
 */
export default function CreateServerBasicFields({
  form,
  hostMemoryTotalMb,
  isBedrock,
  inputClassName,
  onChangeMemory,
  onToggleEula,
}: Omit<Props, 'activePresetId' | 'isTermux' | 'onSelectPreset'>) {
  const { t } = useI18n()
  const minMb = parseJvmMemoryMb(form.min_memory)
  const maxMb = parseJvmMemoryMb(form.max_memory)
  const memoryRangeInvalid = minMb !== null && maxMb !== null && minMb > maxMb
  const exceedsHostWarning =
    hostMemoryTotalMb !== null && maxMb !== null && maxMb > Math.floor(hostMemoryTotalMb * 0.8)
  const showEula = requiresExplicitEula(form.server_type)

  return (
    <div className="space-y-4">
      {!isBedrock && (
        <div className="p-3.5 rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/10 dark:bg-dream-surface/40 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex items-center gap-1.5">
              <Cpu size={14} className="text-pastel-blue dark:text-dream-neon-blue" />
              <span>{t('servers.memory_section_title')}</span>
            </span>
            {hostMemoryTotalMb !== null && (
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-white/80 dark:bg-dream-bg text-gray-600 dark:text-gray-300 border border-pastel-blue/40 dark:border-dream-border">
                {t('servers.host_ram_label', {
                  gb: (hostMemoryTotalMb / 1024).toFixed(1),
                })}
              </span>
            )}
          </div>

          <div className="flex flex-wrap gap-1.5">
            {MEMORY_PRESET_TIERS.map((tier) => {
              const active =
                form.max_memory.trim().toUpperCase() === tier.maxMemory &&
                form.min_memory.trim().toUpperCase() === tier.minMemory
              const tooLarge =
                hostMemoryTotalMb !== null && tier.maxMb > Math.floor(hostMemoryTotalMb * 0.9)
              return (
                <button
                  key={tier.id}
                  type="button"
                  onClick={() =>
                    onChangeMemory({ min_memory: tier.minMemory, max_memory: tier.maxMemory })
                  }
                  className={`px-3 py-1 rounded-xl text-xs font-bold border transition-all ${
                    active
                      ? 'border-pastel-pink dark:border-dream-neon-pink bg-pastel-pink/30 dark:bg-dream-neon-pink/20 text-gray-800 dark:text-white'
                      : 'border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/20'
                  } ${tooLarge ? 'opacity-65' : ''}`}
                >
                  {tier.label}
                </button>
              )
            })}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.min_memory')}
              </label>
              <input
                value={form.min_memory}
                onChange={(e) => onChangeMemory({ min_memory: e.target.value })}
                placeholder="1G"
                className={inputClassName}
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block">
                {t('servers.max_memory')}
              </label>
              <input
                value={form.max_memory}
                onChange={(e) => onChangeMemory({ max_memory: e.target.value })}
                placeholder="4G"
                className={inputClassName}
              />
            </div>
          </div>

          {memoryRangeInvalid && (
            <div className="flex items-start gap-1.5 text-xs font-semibold text-red-600 dark:text-red-400">
              <AlertTriangle size={14} className="shrink-0 mt-0.5" />
              <span>{t('servers.memory_min_gt_max_error')}</span>
            </div>
          )}

          {exceedsHostWarning && hostMemoryTotalMb !== null && (
            <div className="flex items-start gap-1.5 text-xs font-semibold text-amber-700 dark:text-amber-300">
              <AlertTriangle size={14} className="shrink-0 mt-0.5" />
              <span>
                {t('servers.memory_host_limit_warning', {
                  gb: (hostMemoryTotalMb / 1024).toFixed(1),
                })}
              </span>
            </div>
          )}
        </div>
      )}

      {showEula && (
        <label
          htmlFor="create_eula_accepted"
          className="flex items-start gap-2.5 p-3.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border bg-pastel-pink/10 dark:bg-dream-surface/50 cursor-pointer"
        >
          <input
            id="create_eula_accepted"
            type="checkbox"
            checked={Boolean(form.eula_accepted)}
            onChange={(e) => onToggleEula(e.target.checked)}
            className="w-4 h-4 mt-0.5 rounded cursor-pointer shrink-0"
          />
          <span className="text-xs text-gray-700 dark:text-gray-200 leading-relaxed font-semibold">
            {t('servers.eula_checkbox_label')}{' '}
            <a
              href="https://aka.ms/MinecraftEULA"
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-600 dark:text-dream-neon-blue underline"
              onClick={(e) => e.stopPropagation()}
            >
              Minecraft EULA
            </a>
          </span>
        </label>
      )}
    </div>
  )
}

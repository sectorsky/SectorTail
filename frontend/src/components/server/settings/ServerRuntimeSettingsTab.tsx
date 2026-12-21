'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Launch & Resources settings tab grouping memory/GC presets, Java runtime, crash recovery, and process limits.
 * JA: 起動・リソースタブ（メモリ・GCプリセット、Javaランタイム、クラッシュ復旧、詳細起動設定）。
 */

import Link from 'next/link'
import { useState } from 'react'
import { AlertTriangle, ChevronDown, ChevronRight, Coffee, Cpu, Info, SlidersHorizontal } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import ServerLifecycleSettingsCard from '@/components/server/ServerLifecycleSettingsCard'
import ServerResourceLimitsCard from '@/components/server/ServerResourceLimitsCard'
import { parseJvmMemoryMb } from '@/components/server/createServerPresets'
import { evaluateHeapVsRssSafety } from '@/components/server/runtimePresets'
import RuntimePresetsSection from '@/components/server/settings/RuntimePresetsSection'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'
import { JavaRuntime } from '@/types'

interface Props {
  form: ServerSettingsForm
  savedServerType: string
  effectiveServerType: string
  installedJavas: JavaRuntime[]
  cpuQuotaMode?: string | null
  hostMemoryTotalMb?: number | null
  recommendedMajor: number | null
  javaSelectOptions: { value: string; label: string }[]
  launchPreview: string
  launchFileExists: boolean
  canUpdateServer: boolean
  isDirty: boolean
  saving: boolean
  onChangeForm: (patch: Partial<ServerSettingsForm>) => void
  onSave: () => void
  onDiscard: () => void
}

export default function ServerRuntimeSettingsTab({
  form, savedServerType, effectiveServerType, installedJavas,
  cpuQuotaMode = null, hostMemoryTotalMb = null, recommendedMajor,
  javaSelectOptions, launchPreview, launchFileExists,
  canUpdateServer, isDirty, saving, onChangeForm, onSave, onDiscard,
}: Props) {
  const { t } = useI18n()
  const isBedrockType = savedServerType === 'bedrock'
  const isModdedLauncher = savedServerType === 'forge' || savedServerType === 'neoforge'
  const hasPendingTypeChange = effectiveServerType !== savedServerType
  const safety = evaluateHeapVsRssSafety({
    maxMemory: form.max_memory,
    jvmArgs: form.jvm_args,
    memoryMaxMb: form.memory_max_mb,
  })
  const minMb = parseJvmMemoryMb(form.min_memory)
  const maxMb = parseJvmMemoryMb(form.max_memory)
  const memoryRangeInvalid = !isBedrockType && minMb !== null && maxMb !== null && minMb > maxMb

  const [showAdvanced, setShowAdvanced] = useState<boolean>(
    () => Boolean(form.memory_max_mb || form.cpu_quota_percent || safety.isUnsafe),
  )
  const [confirmUnsafeSave, setConfirmUnsafeSave] = useState(false)

  const isCustomJavaMissing = Boolean(
    form.java_version &&
      !installedJavas.some((j) => j.version === form.java_version || String(j.major) === form.java_version),
  )

  const handleSaveClick = () => {
    if (safety.isUnsafe) {
      setConfirmUnsafeSave(true)
      return
    }
    onSave()
  }

  return (
    <div className="space-y-6">
      {hasPendingTypeChange && (
        <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 p-3.5 text-xs font-semibold text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
          <Info size={15} className="mt-0.5 shrink-0" />
          <span>{t('server_settings.runtime_server_type_pending_note')}</span>
        </div>
      )}

      <div className="card-puffy space-y-5 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <Cpu size={20} className="text-pastel-blue" /> {t('server_settings.runtime_section_title')}
          </h2>
          {hostMemoryTotalMb !== null && (
            <span className="rounded-full border border-pastel-blue/40 bg-pastel-blue/10 px-3 py-1 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
              {t('servers.host_ram_label', { gb: (hostMemoryTotalMb / 1024).toFixed(1) })}
            </span>
          )}
        </div>

        <div className="space-y-4">
          {!isBedrockType && (
            <>
              <RuntimePresetsSection form={form} canUpdateServer={canUpdateServer} memoryRangeInvalid={memoryRangeInvalid} onChangeForm={onChangeForm} />
              <div>
                <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
                  <Coffee size={16} className="text-pastel-pink" />
                  <span>{t('server_settings.java_version')}</span>
                </label>
                <select value={form.java_version} onChange={(e) => onChangeForm({ java_version: e.target.value })} disabled={!canUpdateServer} className={SETTINGS_INPUT_CLS + ' font-medium disabled:opacity-60'}>
                  <option value="">
                    {recommendedMajor ? t('server_settings.java_version_auto', { major: recommendedMajor }) : t('server_settings.java_version_auto_plain')}
                  </option>
                  {javaSelectOptions.map((opt) => (<option key={opt.value} value={opt.value}>{opt.label}</option>))}
                  {isCustomJavaMissing && !javaSelectOptions.some((o) => o.value === form.java_version) && (
                    <option value={form.java_version}>Java {form.java_version} ({t('common.unknown')})</option>
                  )}
                </select>
                {isCustomJavaMissing && (
                  <div className="mt-2 space-y-1 rounded-xl border border-amber-300/60 bg-amber-50 p-3 text-xs text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300">
                    <div className="flex items-start gap-1.5 font-semibold">
                      <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                      <span>{t('server_settings.java_version_missing_warning', { version: form.java_version })}</span>
                    </div>
                    <Link href="/admin/java" className="inline-block underline hover:text-amber-800 dark:hover:text-amber-200">{t('server_settings.java_manage_link')} →</Link>
                  </div>
                )}
              </div>
            </>
          )}

          <div>
            <label className="mb-1 block text-sm font-bold text-gray-700 dark:text-white">{t('server_settings.launch_preview_title')}</label>
            <div className="w-full select-all break-all rounded-2xl border-2 border-gray-200 bg-gray-50 px-4 py-2.5 font-mono text-xs text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
              {launchPreview || '…'}
            </div>
            {!launchFileExists && (
              <p className="mt-1 text-xs font-semibold text-red-500">
                {t('server_settings.launch_file_missing_warning', { file: (form.launch_file || '').trim() })}
              </p>
            )}
          </div>
        </div>
      </div>

      <ServerLifecycleSettingsCard
        autoStartOnBoot={form.auto_start_on_boot}
        autoRestartOnCrash={form.auto_restart_on_crash}
        maxCrashRestarts={form.max_crash_restarts}
        crashRestartDelaySec={form.crash_restart_delay_sec}
        onChangeAutoStartOnBoot={(val) => onChangeForm({ auto_start_on_boot: val })}
        onChangeAutoRestartOnCrash={(val) => onChangeForm({ auto_restart_on_crash: val })}
        onChangeMaxCrashRestarts={(val) => onChangeForm({ max_crash_restarts: val })}
        onChangeCrashRestartDelaySec={(val) => onChangeForm({ crash_restart_delay_sec: val })}
        disabled={!canUpdateServer}
      />

      <div className="card-puffy overflow-hidden">
        <button
          type="button"
          onClick={() => setShowAdvanced((v) => !v)}
          className="flex w-full items-center justify-between px-6 py-4 text-sm font-black text-gray-800 transition-colors hover:bg-pastel-blue/10 dark:text-white dark:hover:bg-dream-bg/40"
        >
          <span className="flex items-center gap-2">
            <SlidersHorizontal size={16} className="text-pastel-blue dark:text-dream-neon-blue" />
            <span>{t('server_settings.advanced_runtime_toggle')}</span>
          </span>
          {showAdvanced ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
        </button>
        {showAdvanced && (
          <div className="space-y-5 border-t border-pastel-blue/25 p-6 pt-2 dark:border-dream-border">
            {!isModdedLauncher && (
              <div>
                <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
                  <span>{t('server_settings.launch_file')}</span>
                  <Tooltip text={t('server_settings.launch_file_tip')} />
                </label>
                <input
                  value={form.launch_file}
                  onChange={(e) => onChangeForm({ launch_file: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={isBedrockType ? t('server_settings.launch_file_placeholder_bedrock') : t('server_settings.launch_file_placeholder_java')}
                  className={SETTINGS_INPUT_CLS + ' font-mono text-sm disabled:opacity-60'}
                />
              </div>
            )}
            {!isBedrockType && (
              <div>
                <label className="mb-1 flex items-center gap-1.5 text-sm font-bold text-gray-700 dark:text-white">
                  <span>{t('server_settings.jvm_args')}</span>
                  <Tooltip text={t('server_settings.jvm_args_tip')} />
                </label>
                <input
                  value={form.jvm_args}
                  onChange={(e) => onChangeForm({ jvm_args: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={t('server_settings.jvm_placeholder')}
                  className={SETTINGS_INPUT_CLS + ' font-mono text-sm disabled:opacity-60'}
                />
              </div>
            )}
            <ServerResourceLimitsCard
              memoryMaxMb={form.memory_max_mb}
              cpuQuotaPercent={form.cpu_quota_percent}
              cpuQuotaMode={cpuQuotaMode}
              hostMemoryTotalMb={hostMemoryTotalMb}
              recommendedRssMb={safety.recommendedRssMb}
              disabled={!canUpdateServer}
              onChangeMemoryMaxMb={(val) => onChangeForm({ memory_max_mb: val })}
              onChangeCpuQuotaPercent={(val) => onChangeForm({ cpu_quota_percent: val })}
            />
          </div>
        )}
      </div>

      {safety.isUnsafe && safety.effectiveXmxMb !== null && safety.recommendedRssMb !== null && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-amber-300/70 bg-amber-50 p-4 text-xs text-amber-800 dark:border-amber-700/50 dark:bg-amber-900/25 dark:text-amber-200">
          <div className="flex max-w-2xl items-start gap-2.5">
            <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300" />
            <span>
              {t('server_settings.rss_below_xmx_warning', {
                rss: safety.configuredRssMb ?? 0,
                xmx: safety.effectiveXmxMb,
                recommended: safety.recommendedRssMb,
              })}
            </span>
          </div>
          {canUpdateServer && (
            <button
              type="button"
              onClick={() => onChangeForm({ memory_max_mb: String(safety.recommendedRssMb) })}
              className="rounded-xl border border-amber-500/40 bg-amber-500/20 px-3.5 py-1.5 font-black text-amber-900 transition-colors hover:bg-amber-500/30 dark:text-amber-100"
            >
              {t('server_settings.apply_recommended_rss_btn', { recommended: safety.recommendedRssMb })}
            </button>
          )}
        </div>
      )}

      <ServerSettingsTabFooter
        isDirty={isDirty}
        saving={saving}
        canSave={canUpdateServer && !memoryRangeInvalid}
        saveLabel={t('server_settings.save_changes_btn')}
        onSave={handleSaveClick}
        onDiscard={onDiscard}
      />

      <ConfirmActionModal
        open={confirmUnsafeSave}
        tone="warning"
        title={t('server_settings.unsafe_rss_confirm_title')}
        description={t('server_settings.rss_below_xmx_warning', {
          rss: safety.configuredRssMb ?? 0,
          xmx: safety.effectiveXmxMb ?? 0,
          recommended: safety.recommendedRssMb ?? 0,
        })}
        confirmLabel={t('server_settings.unsafe_rss_confirm_btn')}
        onCancel={() => setConfirmUnsafeSave(false)}
        onConfirm={() => { setConfirmUnsafeSave(false); onSave() }}
      />
    </div>
  )
}

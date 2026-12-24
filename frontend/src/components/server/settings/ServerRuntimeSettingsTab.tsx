'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Launch & Resources settings tab grouping memory/GC presets, Java runtime, crash recovery, and process limits.
 * JA: 起動・リソースタブ（メモリ・GCプリセット、Javaランタイム、クラッシュ復旧、詳細起動設定）。
 */

import Link from 'next/link'
import { useState } from 'react'
import { AlertTriangle, Cpu, Info } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { parseJvmMemoryMb } from '@/components/server/createServerPresets'
import { evaluateHeapVsRssSafety, JVM_GC_PRESETS } from '@/components/server/runtimePresets'
import ServerLifecycleSettingsCard from '@/components/server/ServerLifecycleSettingsCard'
import ServerResourceLimitsCard from '@/components/server/ServerResourceLimitsCard'
import RuntimePresetsSection from '@/components/server/settings/RuntimePresetsSection'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerSettingsForm } from '@/lib/serverSettings'
import { cn } from '@/lib/utils'
import type { JavaRuntime } from '@/types'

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

  const launchFileMissing = !launchFileExists && t('server_settings.launch_file_missing_warning', { file: (form.launch_file || '').trim() })
  const gcPreset = JVM_GC_PRESETS.find((preset) => preset.args.trim() === (form.jvm_args || '').trim())?.id

  return (
    <div className="space-y-6">
      {hasPendingTypeChange && (
        <p className="flex items-start gap-2.5 rounded-3xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-500/10 dark:text-amber-200">
          <Info size={18} aria-hidden="true" className="mt-0.5 shrink-0" /> {t('server_settings.runtime_server_type_pending_note')}
        </p>
      )}

      <SectionCard title={t('server_settings.runtime_section_title')} icon={Cpu}>
        {!isBedrockType && (
          <>
            <Setting id="memory">
              <RuntimePresetsSection form={form} canUpdateServer={canUpdateServer} memoryRangeInvalid={memoryRangeInvalid} hostMemoryTotalMb={hostMemoryTotalMb} onChangeForm={onChangeForm} />
            </Setting>
            <Setting id="java">
              <Field label={t('server_settings.java_version')} hint={t('server_settings.java_version_hint')}>
                <select value={form.java_version} onChange={(e) => onChangeForm({ java_version: e.target.value })} disabled={!canUpdateServer} className={INPUT_CLASS}>
                  <option value="">{recommendedMajor ? t('server_settings.java_version_auto', { major: recommendedMajor }) : t('server_settings.java_version_auto_plain')}</option>
                  {javaSelectOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                  {isCustomJavaMissing && !javaSelectOptions.some((option) => option.value === form.java_version) && (
                    <option value={form.java_version}>Java {form.java_version} ({t('common.unknown')})</option>
                  )}
                </select>
              </Field>
              {isCustomJavaMissing && (
                <p className="mt-2 text-sm font-semibold text-amber-800 dark:text-amber-200">
                  {t('server_settings.java_version_missing_warning', { version: form.java_version })}{' '}
                  <Link href="/admin/java" className="font-bold underline">{t('server_settings.java_manage_link')}</Link>
                </p>
              )}
            </Setting>
          </>
        )}
        {launchFileMissing && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{launchFileMissing}</p>}

        <AdvancedSettings
          ids={['gc', 'jvm_args', 'launch_file', 'limits']}
          contents={[
            ...(isBedrockType ? [] : [t('server_settings.gc_presets_label'), t('server_settings.jvm_args')]),
            ...(isModdedLauncher ? [] : [t('server_settings.launch_file')]),
            t('resource_limits.title'),
            t('server_settings.launch_preview_title'),
          ]}
          forceOpen={safety.isUnsafe || !launchFileExists}
        >
          {!isBedrockType && (
            <Setting id="gc">
              <section role="radiogroup" aria-label={t('server_settings.gc_presets_label')} className="space-y-2.5">
                <h3 className="text-base font-extrabold text-gray-800 dark:text-white">{t('server_settings.gc_presets_label')}</h3>
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {JVM_GC_PRESETS.map((preset) => (
                    <ChoiceCard
                      key={preset.id}
                      selected={gcPreset === preset.id}
                      disabled={!canUpdateServer}
                      onSelect={() => onChangeForm({ jvm_args: preset.args })}
                      title={t(preset.labelKey)}
                      description={[t(preset.descKey), preset.noteKey && t(preset.noteKey)].filter(Boolean).join(t('ui.list_separator'))}
                    />
                  ))}
                </div>
              </section>
            </Setting>
          )}
          {!isBedrockType && (
            <Setting id="jvm_args">
              <Field label={t('server_settings.jvm_args')} hint={t('server_settings.jvm_args_tip')}>
                <input value={form.jvm_args} onChange={(e) => onChangeForm({ jvm_args: e.target.value })} disabled={!canUpdateServer} placeholder={t('server_settings.jvm_placeholder')} className={cn(INPUT_CLASS, 'font-mono text-sm')} />
              </Field>
            </Setting>
          )}
          {!isModdedLauncher && (
            <Setting id="launch_file">
              <Field label={t('server_settings.launch_file')} hint={t('server_settings.launch_file_tip')}>
                <input value={form.launch_file} onChange={(e) => onChangeForm({ launch_file: e.target.value })} disabled={!canUpdateServer} placeholder={t(isBedrockType ? 'server_settings.launch_file_placeholder_bedrock' : 'server_settings.launch_file_placeholder_java')} className={cn(INPUT_CLASS, 'font-mono text-sm')} />
              </Field>
            </Setting>
          )}
          <Setting id="limits">
            <ServerResourceLimitsCard
              memoryMaxMb={form.memory_max_mb}
              cpuQuotaPercent={form.cpu_quota_percent}
              cpuQuotaMode={cpuQuotaMode}
              recommendedRssMb={safety.recommendedRssMb}
              disabled={!canUpdateServer}
              onChangeMemoryMaxMb={(memory_max_mb) => onChangeForm({ memory_max_mb })}
              onChangeCpuQuotaPercent={(cpu_quota_percent) => onChangeForm({ cpu_quota_percent })}
            />
          </Setting>
          {safety.isUnsafe && safety.effectiveXmxMb !== null && safety.recommendedRssMb !== null && (
            <div className="flex flex-wrap items-center gap-3 rounded-3xl bg-amber-50 p-4 dark:bg-amber-500/10">
              <AlertTriangle size={20} aria-hidden="true" className="shrink-0 text-amber-700 dark:text-amber-200" />
              <p className="min-w-0 flex-1 basis-64 text-sm font-semibold text-amber-900 dark:text-amber-100">
                {t('server_settings.rss_below_xmx_warning', { rss: safety.configuredRssMb ?? 0, xmx: safety.effectiveXmxMb, recommended: safety.recommendedRssMb })}
              </p>
              {canUpdateServer && (
                <button type="button" onClick={() => onChangeForm({ memory_max_mb: String(safety.recommendedRssMb) })} className="btn-plain min-h-11 px-4 text-sm">{t('server_settings.apply_recommended_rss_btn', { recommended: safety.recommendedRssMb })}</button>
              )}
            </div>
          )}
          <section className="space-y-1.5">
            <h3 className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('server_settings.launch_preview_title')}</h3>
            <code className="block select-all break-all rounded-2xl bg-white/80 px-4 py-3 font-mono text-sm text-gray-700 dark:bg-dream-surface dark:text-gray-200">{launchPreview || '…'}</code>
          </section>
        </AdvancedSettings>
      </SectionCard>

      <ServerLifecycleSettingsCard
        autoStartOnBoot={form.auto_start_on_boot}
        autoRestartOnCrash={form.auto_restart_on_crash}
        maxCrashRestarts={form.max_crash_restarts}
        crashRestartDelaySec={form.crash_restart_delay_sec}
        onChangeAutoStartOnBoot={(auto_start_on_boot) => onChangeForm({ auto_start_on_boot })}
        onChangeAutoRestartOnCrash={(auto_restart_on_crash) => onChangeForm({ auto_restart_on_crash })}
        onChangeMaxCrashRestarts={(max_crash_restarts) => onChangeForm({ max_crash_restarts })}
        onChangeCrashRestartDelaySec={(crash_restart_delay_sec) => onChangeForm({ crash_restart_delay_sec })}
        disabled={!canUpdateServer}
      />

      <ServerSettingsTabFooter
        isDirty={isDirty}
        saving={saving}
        canSave={canUpdateServer}
        invalid={memoryRangeInvalid}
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

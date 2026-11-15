'use client'

/**
 * EN: Launch & Resources settings tab grouping JVM/Java launch parameters, crash recovery lifecycle, and process limits.
 * JA: 起動・リソースタブ。JVM・Java起動設定、自動起動・クラッシュ復旧、およびハードリソース制限を同一フォームとして一括保存する。
 */

import Link from 'next/link'
import { AlertTriangle, Coffee, Cpu, Info } from 'lucide-react'
import ServerLifecycleSettingsCard from '@/components/server/ServerLifecycleSettingsCard'
import ServerResourceLimitsCard from '@/components/server/ServerResourceLimitsCard'
import ServerSettingsTabFooter from '@/components/server/settings/ServerSettingsTabFooter'
import { useI18n } from '@/contexts/I18nContext'
import { ServerSettingsForm, SETTINGS_INPUT_CLS } from '@/lib/serverSettings'
import { JavaRuntime } from '@/types'

interface Props {
  form: ServerSettingsForm
  savedServerType: string
  effectiveServerType: string
  installedJavas: JavaRuntime[]
  cpuQuotaMode?: string | null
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
  form,
  savedServerType,
  effectiveServerType,
  installedJavas,
  cpuQuotaMode = null,
  recommendedMajor,
  javaSelectOptions,
  launchPreview,
  launchFileExists,
  canUpdateServer,
  isDirty,
  saving,
  onChangeForm,
  onSave,
  onDiscard,
}: Props) {
  const { t } = useI18n()
  const isBedrockType = savedServerType === 'bedrock'
  const isModdedLauncher = savedServerType === 'forge' || savedServerType === 'neoforge'
  const hasPendingTypeChange = effectiveServerType !== savedServerType

  const isCustomJavaMissing = Boolean(
    form.java_version &&
      !installedJavas.some(
        (j) => j.version === form.java_version || String(j.major) === form.java_version,
      ),
  )

  return (
    <div className="space-y-6">
      {hasPendingTypeChange && (
        <div className="p-3.5 rounded-2xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs font-semibold text-amber-700 dark:text-amber-300 flex items-start gap-2">
          <Info size={15} className="shrink-0 mt-0.5" />
          <span>{t('server_settings.runtime_server_type_pending_note')}</span>
        </div>
      )}

      {/* EN: Database-persisted launch, JVM, Java runtime, lifecycle watchdog, and resource limit cards.
          JA: 起動コマンド・Java環境・自動復旧・リソース制限カード群（下部共通保存バーで一括保存）。 */}
      <div className="card-puffy p-6 space-y-5">
        <h2 className="font-black text-gray-800 dark:text-white text-xl flex items-center gap-2">
          <Cpu size={20} className="text-pastel-blue" /> {t('server_settings.runtime_section_title')}
        </h2>

        <div className="space-y-4">
          {!isModdedLauncher && (
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.launch_file')}
              </label>
              <input
                value={form.launch_file}
                onChange={(e) => onChangeForm({ launch_file: e.target.value })}
                disabled={!canUpdateServer}
                placeholder={
                  isBedrockType
                    ? t('server_settings.launch_file_placeholder_bedrock')
                    : t('server_settings.launch_file_placeholder_java')
                }
                className={SETTINGS_INPUT_CLS + ' font-mono text-sm disabled:opacity-60'}
              />
              <p className="text-xs text-gray-400 mt-1">
                {isBedrockType
                  ? t('server_settings.launch_file_hint_bedrock')
                  : t('server_settings.launch_file_hint_java')}
              </p>
            </div>
          )}

          {!isBedrockType && (
            <>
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

              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.jvm_args')}
                </label>
                <input
                  value={form.jvm_args}
                  onChange={(e) => onChangeForm({ jvm_args: e.target.value })}
                  disabled={!canUpdateServer}
                  placeholder={t('server_settings.jvm_placeholder')}
                  className={SETTINGS_INPUT_CLS + ' font-mono text-sm disabled:opacity-60'}
                />
              </div>

              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1 flex items-center gap-1.5">
                  <Coffee size={16} className="text-pastel-pink" />
                  <span>{t('server_settings.java_version')}</span>
                </label>
                <select
                  value={form.java_version}
                  onChange={(e) => onChangeForm({ java_version: e.target.value })}
                  disabled={!canUpdateServer}
                  className={SETTINGS_INPUT_CLS + ' font-medium disabled:opacity-60'}
                >
                  <option value="">
                    {recommendedMajor
                      ? t('server_settings.java_version_auto', { major: recommendedMajor })
                      : t('server_settings.java_version_auto_plain')}
                  </option>
                  {javaSelectOptions.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                  {isCustomJavaMissing &&
                    !javaSelectOptions.some((opt) => opt.value === form.java_version) && (
                      <option value={form.java_version}>
                        Java {form.java_version} ({t('common.unknown')})
                      </option>
                    )}
                </select>

                {isCustomJavaMissing && (
                  <div className="mt-2 p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 space-y-1">
                    <div className="flex items-start gap-1.5 font-semibold">
                      <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                      <span>
                        {t('server_settings.java_version_missing_warning', {
                          version: form.java_version,
                        })}
                      </span>
                    </div>
                    <Link
                      href="/admin/java"
                      className="underline hover:text-amber-800 dark:hover:text-amber-200 inline-block"
                    >
                      {t('server_settings.java_manage_link')} →
                    </Link>
                  </div>
                )}
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.java_version_hint')}</p>
              </div>
            </>
          )}

          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
              {t('server_settings.launch_preview_title')}
            </label>
            <div className="w-full px-4 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border bg-gray-50 dark:bg-dream-bg font-mono text-xs text-gray-700 dark:text-gray-200 break-all select-all">
              {launchPreview || '…'}
            </div>
            {!launchFileExists && (
              <p className="text-xs text-red-500 font-semibold mt-1">
                {t('server_settings.launch_file_missing_warning', {
                  file: (form.launch_file || '').trim(),
                })}
              </p>
            )}
            <p className="text-xs text-gray-400 mt-1">{t('server_settings.launch_preview_hint')}</p>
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

      <ServerResourceLimitsCard
        memoryMaxMb={form.memory_max_mb}
        cpuQuotaPercent={form.cpu_quota_percent}
        cpuQuotaMode={cpuQuotaMode}
        disabled={!canUpdateServer}
        onChangeMemoryMaxMb={(val) => onChangeForm({ memory_max_mb: val })}
        onChangeCpuQuotaPercent={(val) => onChangeForm({ cpu_quota_percent: val })}
      />

      <ServerSettingsTabFooter
        isDirty={isDirty}
        saving={saving}
        canSave={canUpdateServer}
        saveLabel={t('server_settings.save_changes_btn')}
        onSave={onSave}
        onDiscard={onDiscard}
      />
    </div>
  )
}

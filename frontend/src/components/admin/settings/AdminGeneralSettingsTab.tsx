'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Basic shared settings: language, time zone, recovery after a crash, backups, and records. Language files and
 *     the monitoring method are folded away.
 * JA: 全体の基本設定。言語、時刻、クラッシュ後の再起動、バックアップ、記録を扱う。言語ファイルと監視の方式は折りたたむ。
 */
import { Check, Download, RefreshCw, Trash2, Upload } from 'lucide-react'
import LanguageSelector from '@/components/LanguageSelector'
import TimezonePicker from '@/components/TimezonePicker'
import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { AdminSettingsValues } from '@/hooks/useAdminSettings'

const ADVANCED_NAMES = ['BACKUP_ALLOW_PRIVATE_NETWORK', 'BACKUP_COMMAND_HOOK_TIMEOUT_SECONDS']

interface Props {
  canWriteSettings: boolean
  settings: AdminSettingsValues
  onChangeField: (key: keyof AdminSettingsValues, val: string) => void
  pendingLang: string | null
  appliedLang: string
  langApplying: boolean
  onSelectLang: (code: string) => void
  onApplyLang: () => Promise<void>
  languageFiles: Array<{ code: string; label: string; is_standard?: boolean }>
  languageBusy: boolean
  onUploadLanguage: (file?: File) => Promise<void>
  onDownloadLanguage: (code: string) => Promise<void>
  onRequestDeleteLanguage: (code: string) => void
}

export default function AdminGeneralSettingsTab({
  canWriteSettings, settings, onChangeField, pendingLang, appliedLang, langApplying, onSelectLang, onApplyLang,
  languageFiles, languageBusy, onUploadLanguage, onDownloadLanguage, onRequestDeleteLanguage,
}: Props) {
  const { t } = useI18n()
  const selectedLang = pendingLang ?? settings.language
  const canApply = canWriteSettings && selectedLang !== appliedLang

  return (
    <div className="space-y-5">
      <SectionCard title={t('settings.language_time_section')}>
        <div className="grid gap-5 md:grid-cols-2">
          <Setting id="language" className="space-y-2.5">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('settings.language_label')}</p>
            <LanguageSelector value={selectedLang} onChange={onSelectLang} fullWidth disabled={!canWriteSettings} />
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('settings.language_desc')}</p>
            {canApply && (
              <button type="button" onClick={() => void onApplyLang()} disabled={langApplying} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm disabled:opacity-50">
                {langApplying ? <RefreshCw size={16} aria-hidden="true" className="animate-spin" /> : <Check size={16} aria-hidden="true" />}
                {langApplying ? t('settings.applying_lang_btn') : t('settings.apply_lang_btn')}
              </button>
            )}
          </Setting>
          <Setting id="timezone">
            <TimezonePicker
              label={t('settings.timezone_section')}
              helperText={t('settings.timezone_desc')}
              value={settings.timezone}
              onChange={(iana) => onChangeField('timezone', iana)}
              showFollowsGlobalHint={false}
              disabled={!canWriteSettings}
            />
          </Setting>
        </div>
        <AdvancedSection title={t('common.language_file')} contents={languageFiles.map((file) => file.label || file.code)}>
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('common.language_file_desc')}</p>
          <ul className="divide-y divide-pastel-blue/25 rounded-2xl border border-line bg-white dark:divide-dream-border dark:bg-dream-surface">
            {languageFiles.map((file) => (
              <li key={file.code} className="flex items-center gap-2 py-1 pl-4 pr-1.5">
                <span className="min-w-0 flex-1 truncate text-sm font-bold text-gray-800 dark:text-white">{file.label || file.code} <span className="tabular-nums text-xs font-medium text-gray-600 dark:text-gray-300">{file.code}</span></span>
                <button type="button" onClick={() => void onDownloadLanguage(file.code)} aria-label={`${t('common.download')}: ${file.code}`} title={t('common.download')} className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-xl text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-bg">
                  <Download size={17} aria-hidden="true" />
                </button>
                {canWriteSettings && !file.is_standard && (
                  <button type="button" disabled={languageBusy} onClick={() => onRequestDeleteLanguage(file.code)} aria-label={`${t('common.delete')}: ${file.code}`} title={t('common.delete')} className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-xl text-red-600 hover:bg-red-50 disabled:opacity-50 dark:text-red-300 dark:hover:bg-red-900/30">
                    <Trash2 size={17} aria-hidden="true" />
                  </button>
                )}
              </li>
            ))}
          </ul>
          {canWriteSettings && (
            <label className="btn-plain inline-flex min-h-11 cursor-pointer items-center gap-2 px-5 text-sm">
              <Upload size={16} aria-hidden="true" /> {t('common.upload')} (.json)
              <input type="file" accept=".json,application/json" className="sr-only" disabled={languageBusy} onChange={(event) => { void onUploadLanguage(event.target.files?.[0]); event.currentTarget.value = '' }} />
            </label>
          )}
        </AdvancedSection>
      </SectionCard>

      <SectionCard title={t('settings.care_section')} description={t('settings.care_desc')}>
        <Setting id="auto_restart">
          <Switch
            checked={settings.auto_restart_on_crash === 'true'}
            disabled={!canWriteSettings}
            onChange={(checked) => onChangeField('auto_restart_on_crash', String(checked))}
            label={t('settings.auto_restart')}
            description={t('settings.tip_auto_restart')}
          />
        </Setting>
        <div className="grid gap-5 md:grid-cols-2">
          {['BACKUP_MAX_COUNT', 'METRICS_INTERVAL_SECONDS', 'METRICS_RETENTION_DAYS'].map((name) => <RuntimeSettingField key={name} name={name} />)}
        </div>
        <AdvancedSettings ids={['player_probe', ...ADVANCED_NAMES]} contents={[t('settings.metrics_player_probe_mode'), t('settings.metrics_console_probe_interval'), ...ADVANCED_NAMES.map((name) => t(`runtime_settings.fields.${name}.label`))]}>
          <Setting id="player_probe">
            <Field label={t('settings.metrics_player_probe_mode')} hint={t('settings.metrics_player_probe_mode_hint')}>
              <select value={settings.metrics_player_probe_mode} disabled={!canWriteSettings} onChange={(event) => onChangeField('metrics_player_probe_mode', event.target.value)} className={INPUT_CLASS}>
                {['auto', 'log_only', 'console_list'].map((mode) => <option key={mode} value={mode}>{t(`settings.metrics_player_probe_mode_${mode}`)}</option>)}
              </select>
            </Field>
          </Setting>
          <Field label={t('settings.metrics_console_probe_interval')} hint={t('settings.metrics_console_probe_interval_hint')}>
            <input type="number" min={10} max={3600} disabled={!canWriteSettings} value={settings.metrics_console_probe_interval_seconds} onChange={(event) => onChangeField('metrics_console_probe_interval_seconds', event.target.value)} className={INPUT_CLASS} />
          </Field>
          {ADVANCED_NAMES.map((name) => <RuntimeSettingField key={name} name={name} />)}
        </AdvancedSettings>
      </SectionCard>
    </div>
  )
}

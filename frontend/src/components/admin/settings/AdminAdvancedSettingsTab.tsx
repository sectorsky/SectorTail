'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings few people need: detailed Java figures, how long records are kept, and values from the .env file.
 * JA: 必要な人が限られる設定。Java のくわしい計測、記録を残す期間、.env ファイルの内容を扱う。
 */
import { useMemo } from 'react'
import PrivacyRetentionCard from '@/components/admin/settings/PrivacyRetentionCard'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CopyField from '@/components/ui/CopyField'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { AdminSettingsValues, EnvEntry } from '@/hooks/useAdminSettings'
import { translateKeySafe } from '@/lib/utils'

const JMX_JVM_SNIPPET = '-javaagent:/path/to/jmx_prometheus_javaagent.jar=127.0.0.1:9404:/path/to/config.yaml'

interface Props {
  canWriteSettings: boolean
  settings: AdminSettingsValues
  onChangeField: (key: keyof AdminSettingsValues, val: string) => void
  envList: EnvEntry[]
}

export default function AdminAdvancedSettingsTab({ canWriteSettings, settings, onChangeField, envList }: Props) {
  const { t } = useI18n()
  const jmxEnabled = settings.metrics_jmx_enabled === 'true'
  const envRows = useMemo(() => envList.map((row) => ({
    key: row.key,
    label: translateKeySafe(t, `settings.env_keys.${row.key}`, row.key),
    value: row.is_set ? row.value : t('settings.env_not_set'),
  })), [envList, t])

  return (
    <div className="space-y-5">
      <PrivacyRetentionCard canWriteSettings={canWriteSettings} />

      <SectionCard title={t('settings.jmx_section_title')} description={t('settings.jmx_section_desc')}>
        <Switch checked={jmxEnabled} disabled={!canWriteSettings} onChange={(checked) => onChangeField('metrics_jmx_enabled', String(checked))} label={t('settings.jmx_enabled_label')} />
        <Field label={t('settings.jmx_url_label')} hint={t('settings.jmx_loopback_hint')}>
          <input type="text" disabled={!canWriteSettings} value={settings.metrics_jmx_url} onChange={(event) => onChangeField('metrics_jmx_url', event.target.value)} placeholder="http://127.0.0.1:9404/metrics" className={INPUT_CLASS} />
        </Field>
        <AdvancedSection title={t('settings.jmx_guide_toggle')} contents={[]}>
          <CopyField label={t('settings.jmx_guide_label')} value={JMX_JVM_SNIPPET} hint={t('settings.jmx_guide_desc')} />
        </AdvancedSection>
      </SectionCard>

      <SectionCard title={t('settings.env_section')} description={t('settings.env_desc')}>
        {envRows.length === 0 ? (
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('settings.env_unavailable')}</p>
        ) : (
          <dl className="divide-y divide-pastel-blue/25 dark:divide-dream-border">
            {envRows.map(({ key, label, value }) => (
              <div key={key} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-0.5 py-2.5">
                <dt className="min-w-0 text-sm font-bold text-gray-800 dark:text-white">
                  {label} <span className="ml-1 font-mono text-xs font-normal text-gray-600 dark:text-gray-300">{key}</span>
                </dt>
                <dd className="min-w-0 break-all font-mono text-sm text-gray-700 dark:text-gray-200">{value}</dd>
              </div>
            ))}
          </dl>
        )}
      </SectionCard>
    </div>
  )
}

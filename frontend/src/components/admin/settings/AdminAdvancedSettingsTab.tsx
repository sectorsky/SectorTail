'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings few people need: stored records, limits, detailed Java figures, and what only .env can change.
 * JA: 必要な人が限られる設定。残している記録、各種の上限、Java のくわしい計測、.env でだけ変えられる設定を扱う。
 */
import EnvOnlyCard from '@/components/admin/settings/EnvOnlyCard'
import LimitsCard from '@/components/admin/settings/LimitsCard'
import PrivacyRetentionCard from '@/components/admin/settings/PrivacyRetentionCard'
import { Setting } from '@/components/server/settings/SettingFocus'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CopyField from '@/components/ui/CopyField'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import type { AdminSettingsValues, EnvEntry } from '@/hooks/useAdminSettings'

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

  return (
    <div className="space-y-5">
      <Setting id="privacy"><PrivacyRetentionCard canWriteSettings={canWriteSettings} /></Setting>

      <LimitsCard />

      <Setting id="jmx">
        <SectionCard title={t('settings.jmx_section_title')} description={t('settings.jmx_section_desc')}>
          <Switch checked={jmxEnabled} disabled={!canWriteSettings} onChange={(checked) => onChangeField('metrics_jmx_enabled', String(checked))} label={t('settings.jmx_enabled_label')} />
          <Field label={t('settings.jmx_url_label')} hint={t('settings.jmx_loopback_hint')}>
            <input type="text" disabled={!canWriteSettings} value={settings.metrics_jmx_url} onChange={(event) => onChangeField('metrics_jmx_url', event.target.value)} placeholder="http://127.0.0.1:9404/metrics" className={INPUT_CLASS} />
          </Field>
          <AdvancedSection title={t('settings.jmx_guide_toggle')} contents={[]}>
            <CopyField label={t('settings.jmx_guide_label')} value={JMX_JVM_SNIPPET} hint={t('settings.jmx_guide_desc')} />
          </AdvancedSection>
        </SectionCard>
      </Setting>

      <EnvOnlyCard entries={envList} />
    </div>
  )
}

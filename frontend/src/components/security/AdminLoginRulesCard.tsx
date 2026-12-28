'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How long a login lasts, and less common rules on HTTPS, two-step login, and temporary permissions.
 * JA: ログインを保つ時間と、HTTPS・2 段階認証・期限付きの権限に関する、あまり使わない決まり。
 */
import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import SettingsSaveBar from '@/components/admin/settings/SettingsSaveBar'
import { AdvancedSettings, FocusFromHash } from '@/components/server/settings/SettingFocus'
import LoadingSpinner from '@/components/LoadingSpinner'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { useRuntimeSettings } from '@/hooks/useRuntimeSettings'

const ADVANCED = ['HSTS_ENABLED', 'HSTS_MAX_AGE', 'MFA_ISSUER_NAME', 'GRANT_EXPIRY_NOTIFY_MINUTES', 'GRANT_EXPIRY_CHECK_INTERVAL_SECONDS']

export default function AdminLoginRulesCard() {
  const { t } = useI18n()
  const { loading, dirty, saving, save } = useRuntimeSettings()
  return (
    <>
      <SectionCard title={t('security.login_rules_title')} description={t('security.login_rules_desc')}>
        {loading ? <LoadingSpinner size="sm" className="py-6" /> : (
          <>
            <FocusFromHash />
            <RuntimeSettingField name="JWT_EXPIRE_MINUTES" />
            <AdvancedSettings ids={ADVANCED} contents={ADVANCED.map((name) => t(`runtime_settings.fields.${name}.label`))}>
              {ADVANCED.map((name) => <RuntimeSettingField key={name} name={name} />)}
            </AdvancedSettings>
          </>
        )}
      </SectionCard>
      {dirty && <SettingsSaveBar saving={saving} onSave={() => void save()} />}
    </>
  )
}

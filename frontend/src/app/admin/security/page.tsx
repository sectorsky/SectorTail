'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sign-in safety for everyone. Settings for the reader's own account live on /security.
 * JA: 全員のログインの安全に関わる設定。自分のアカウントの設定は /security にある。
 */
import Link from 'next/link'
import AppLayout from '@/components/layout/AppLayout'
import AdminLoginRulesCard from '@/components/security/AdminLoginRulesCard'
import AdminMfaPolicyCard from '@/components/security/AdminMfaPolicyCard'
import AdminSsoProvidersCard from '@/components/security/AdminSsoProvidersCard'
import AdminWebAuthnSettingsCard from '@/components/security/AdminWebAuthnSettingsCard'
import SessionsCard from '@/components/security/SessionsCard'
import { AdvancedSettings, Setting, SettingFocusProvider } from '@/components/server/settings/SettingFocus'
import PageIntro from '@/components/ui/PageIntro'
import { useI18n } from '@/contexts/I18nContext'
import { RuntimeSettingsProvider } from '@/hooks/useRuntimeSettings'

export default function AdminSecurityPage() {
  const { t } = useI18n()
  return (
    <AppLayout title={t('security.admin_title')} adminOnly maxWidth="form">
      <SettingFocusProvider>
        <div className="space-y-5">
          <PageIntro
            description={t('security.admin_desc')}
            actions={<Link href="/security" className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('security.personal_link_btn')}</Link>}
          />
          <AdminMfaPolicyCard />
          <SessionsCard scope="everyone" />
          <AdminSsoProvidersCard />
          <Setting id="passkeys">
            <AdvancedSettings title={t('admin.webauthn.title')} ids={['passkeys']} contents={[t('admin.webauthn.require_uv_label'), t('admin.webauthn.rp_id_label'), t('admin.webauthn.origins_label')]}>
              <AdminWebAuthnSettingsCard />
            </AdvancedSettings>
          </Setting>
          <RuntimeSettingsProvider><AdminLoginRulesCard /></RuntimeSettingsProvider>
        </div>
      </SettingFocusProvider>
    </AppLayout>
  )
}

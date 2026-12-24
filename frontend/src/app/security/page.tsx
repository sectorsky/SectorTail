'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Safety of the reader's own account. Settings that apply to everyone live on /admin/security.
 * JA: 自分のアカウントを守る設定。全員に関わる設定は /admin/security にある。
 */
import AppLayout from '@/components/layout/AppLayout'
import MfaSetupCard from '@/components/security/MfaSetupCard'
import PasskeyManagerCard from '@/components/security/PasskeyManagerCard'
import PasswordChangeCard from '@/components/security/PasswordChangeCard'
import PersonalAccountToolsCard from '@/components/security/PersonalAccountToolsCard'
import SessionsCard from '@/components/security/SessionsCard'
import SsoLinksCard from '@/components/security/SsoLinksCard'
import PageIntro from '@/components/ui/PageIntro'
import { useI18n } from '@/contexts/I18nContext'

export default function PersonalSecurityPage() {
  const { t } = useI18n()
  return (
    <AppLayout title={t('security.personal_title')} maxWidth="form">
      <div className="space-y-5">
        <PageIntro description={t('security.personal_desc')} />
        <MfaSetupCard />
        <PasskeyManagerCard />
        <PasswordChangeCard />
        <SsoLinksCard />
        <SessionsCard scope="mine" />
        <PersonalAccountToolsCard />
      </div>
    </AppLayout>
  )
}

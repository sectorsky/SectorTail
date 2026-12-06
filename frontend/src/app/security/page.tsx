'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal account security page (/security) for password changes, TOTP MFA, recovery codes, and active sessions.
 * JA: 全ユーザーが利用できる個人セキュリティ設定ページ (/security)。パスワード変更・MFA・リカバリーコード・セッション管理を提供する。
 */

import AppLayout from '@/components/layout/AppLayout'
import MfaSetupCard from '@/components/security/MfaSetupCard'
import PasskeyManagerCard from '@/components/security/PasskeyManagerCard'
import PasswordChangeCard from '@/components/security/PasswordChangeCard'
import PersonalAccountToolsCard from '@/components/security/PersonalAccountToolsCard'
import PersonalSessionsCard from '@/components/security/PersonalSessionsCard'
import SsoLinksCard from '@/components/security/SsoLinksCard'
import { useI18n } from '@/contexts/I18nContext'

export default function PersonalSecurityPage() {
  const { t } = useI18n()

  return (
    <AppLayout title={t('security.personal_title')} maxWidth="form">
      <div className="space-y-6">
        <p className="text-sm font-semibold text-gray-500 dark:text-gray-400">
          {t('security.personal_desc')}
        </p>

        {/* EN: Group password changes and personal account utilities side-by-side on desktop screens.
            JA: PC 表示時はパスワード変更カードと個人アカウントツールカードを横並び 2 列に配置する。 */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 items-stretch">
          <div className="lg:col-span-7">
            <PasswordChangeCard />
          </div>
          <div className="lg:col-span-5">
            <PersonalAccountToolsCard />
          </div>
        </div>

        <MfaSetupCard />
        <PasskeyManagerCard />
        <SsoLinksCard />
        <PersonalSessionsCard />
      </div>
    </AppLayout>
  )
}

'use client'

/**
 * EN: Personal account security page (/security) for password changes, TOTP MFA, recovery codes, and active sessions.
 * JA: 全ユーザーが利用できる個人セキュリティ設定ページ (/security)。パスワード変更・MFA・リカバリーコード・セッション管理を提供する。
 */

import AppLayout from '@/components/layout/AppLayout'
import MfaSetupCard from '@/components/security/MfaSetupCard'
import PasswordChangeCard from '@/components/security/PasswordChangeCard'
import PersonalAccountToolsCard from '@/components/security/PersonalAccountToolsCard'
import PersonalSessionsCard from '@/components/security/PersonalSessionsCard'
import { useI18n } from '@/contexts/I18nContext'

export default function PersonalSecurityPage() {
  const { t } = useI18n()

  return (
    <AppLayout title={t('security.personal_title')}>
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <h1 className="text-2xl font-black text-gray-800 dark:text-white">
            {t('security.personal_title')}
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {t('security.personal_desc')}
          </p>
        </div>

        <PasswordChangeCard />
        <MfaSetupCard />
        <PersonalSessionsCard />
        <PersonalAccountToolsCard />
      </div>
    </AppLayout>
  )
}

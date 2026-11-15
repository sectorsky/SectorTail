'use client'

/**
 * EN: Administrator security page (/admin/security) combining personal MFA, personal sessions, and global session management.
 * JA: 管理者向けセキュリティ設定ページ (/admin/security)。MFA・自己セッション・全ユーザーセッション管理を提供する。
 */

import { ShieldCheck } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import AdminSessionsCard from '@/components/security/AdminSessionsCard'
import MfaSetupCard from '@/components/security/MfaSetupCard'
import PersonalSessionsCard from '@/components/security/PersonalSessionsCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

export default function SecurityPage() {
  const { t } = useI18n()
  const { user } = useAuth()

  return (
    <AppLayout requiredPermission="user.read" title={t('security.title')}>
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex items-center gap-3">
          <ShieldCheck size={20} className="text-pastel-pink" />
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('security.title')}</h2>
            <p className="text-xs text-gray-400">{t('security.desc')}</p>
          </div>
        </div>

        {/* EN: MFA and recovery codes configuration card. / JA: MFA・リカバリーコード設定カード。 */}
        <MfaSetupCard />

        {/* EN: Personal active sessions card. / JA: 自分のアクティブセッション管理カード。 */}
        <PersonalSessionsCard />

        {/* EN: Administrator card for viewing and revoking active sessions across all users.
            JA: 全ユーザーのアクティブセッションを確認・失効できる管理者向け専用カード。 */}
        {user?.role === 'admin' && <AdminSessionsCard />}
      </div>
    </AppLayout>
  )
}

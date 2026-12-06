'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Global security administration console (/admin/security) managing MFA compliance and active user sessions.
 * JA: 管理者専用セキュリティ設定画面 (/admin/security)。全ユーザーの MFA 適合状況およびセッション管理を提供する。
 */
import Link from 'next/link'
import { ArrowRight, KeyRound } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import AdminMfaPolicyCard from '@/components/security/AdminMfaPolicyCard'
import AdminSessionsCard from '@/components/security/AdminSessionsCard'
import AdminSsoProvidersCard from '@/components/security/AdminSsoProvidersCard'
import AdminWebAuthnSettingsCard from '@/components/security/AdminWebAuthnSettingsCard'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Renders global admin-only MFA policy overview, cross-user session controls, and link to personal security.
 * JA: 個人アカウントセキュリティへの誘導バナー、全体 MFA 運用カード、および全体セッション管理カードを描画。
 */
export default function AdminSecurityPage() {
  const { t } = useI18n()

  return (
    <AppLayout title={t('security.admin_title')} adminOnly maxWidth="standard">
      <div className="space-y-6">
        <div className="card-puffy p-4 flex flex-wrap items-center justify-between gap-3 bg-gradient-to-r from-pastel-blue/15 to-pastel-pink/15 dark:from-dream-surface dark:to-dream-surface">
          <div className="flex items-start gap-2.5">
            <KeyRound size={18} className="text-blue-500 dark:text-dream-neon-blue mt-0.5 flex-shrink-0" />
            <div className="text-xs space-y-0.5">
              <p className="font-black text-gray-800 dark:text-white">{t('security.personal_banner_title')}</p>
              <p className="font-semibold text-gray-500 dark:text-gray-300">{t('security.personal_banner_desc')}</p>
            </div>
          </div>
          <Link
            href="/security"
            className="btn-puffy px-3.5 py-2 text-xs font-black text-gray-700 inline-flex items-center gap-1.5 whitespace-nowrap"
          >
            <span>{t('security.personal_link_btn')}</span>
            <ArrowRight size={13} />
          </Link>
        </div>

        <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
          <div className="min-w-0 xl:col-span-5">
            <AdminMfaPolicyCard />
          </div>
          <div className="min-w-0 xl:col-span-7">
            <AdminSessionsCard />
          </div>
        </div>

        <AdminWebAuthnSettingsCard />
        <AdminSsoProvidersCard />
      </div>
    </AppLayout>
  )
}

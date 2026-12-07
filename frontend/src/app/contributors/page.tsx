'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Public and authenticated Contributors & Sponsors showcase route (/contributors).
 * JA: 未ログイン・ログイン後の双方から閲覧可能な貢献者・支援者紹介ルート (/contributors)。
 */
import ContributorsPageView from '@/components/community/ContributorsPageView'
import PublicOrAppLayout from '@/components/community/PublicOrAppLayout'
import { useI18n } from '@/contexts/I18nContext'

export default function ContributorsPage() {
  const { t } = useI18n()
  return (
    <PublicOrAppLayout title={t('nav.contributors')}>
      <ContributorsPageView />
    </PublicOrAppLayout>
  )
}

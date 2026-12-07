'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Public and authenticated Support & Donate page route (/support).
 * JA: 未ログイン・ログイン後の双方から閲覧可能な寄付・支援ページルート (/support)。
 */
import PublicOrAppLayout from '@/components/community/PublicOrAppLayout'
import SupportPageView from '@/components/community/SupportPageView'
import { useI18n } from '@/contexts/I18nContext'

export default function SupportPage() {
  const { t } = useI18n()
  return (
    <PublicOrAppLayout title={t('nav.support')}>
      <SupportPageView />
    </PublicOrAppLayout>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Global automation page (/admin/automation).
 * JA: 全体オートメーション画面 (/admin/automation)。
 */

import { Suspense } from 'react'

import AutomationListView from '@/components/automation/AutomationListView'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

export default function AdminAutomationPage() {
  const { t } = useI18n()
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'

  return (
    <AppLayout requiredPermission="menu.automation.read" title={t('automation.title')} maxWidth="standard">
      <Suspense fallback={<LoadingSpinner className="py-12" />}>
        <AutomationListView canWrite={isAdmin} canExecute={isAdmin} />
      </Suspense>
    </AppLayout>
  )
}

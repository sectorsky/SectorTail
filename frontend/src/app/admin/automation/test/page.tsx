'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Global automation test page (/admin/automation/test).
 * JA: 全体オートメーションのテスト画面 (/admin/automation/test)。
 */

import { Suspense } from 'react'

import AutomationTestView from '@/components/automation/AutomationTestView'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

export default function AdminAutomationTestPage() {
  const { t } = useI18n()

  return (
    <AppLayout requiredPermission="menu.automation.read" title={t('automation.test_console.page_title')} maxWidth="standard">
      <Suspense fallback={<LoadingSpinner className="py-12" />}>
        <AutomationTestView backHref="/admin/automation" />
      </Suspense>
    </AppLayout>
  )
}

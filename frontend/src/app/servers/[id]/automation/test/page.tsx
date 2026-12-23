'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server automation test page (/servers/[id]/automation/test).
 * JA: サーバー別オートメーションのテスト画面 (/servers/[id]/automation/test)。
 */

import { useParams } from 'next/navigation'
import { Suspense } from 'react'

import AutomationTestView from '@/components/automation/AutomationTestView'
import BackButton from '@/components/BackButton'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'

export default function ServerAutomationTestPage() {
  const serverId = useParams().id as string
  const { title } = useServerPageTitle(serverId, 'automation.test_console.page_title')

  return (
    <AppLayout requiredPermission="server.automation.read" title={title} maxWidth="standard">
      <div className="space-y-6">
        <BackButton serverId={serverId} />
        <Suspense fallback={<LoadingSpinner className="py-12" />}>
          <AutomationTestView serverId={serverId} backHref={`/servers/${serverId}/automation`} />
        </Suspense>
      </div>
    </AppLayout>
  )
}

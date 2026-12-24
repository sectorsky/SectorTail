'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server automation page (/servers/[id]/automation).
 * JA: サーバー別オートメーション画面 (/servers/[id]/automation)。
 */

import { useParams } from 'next/navigation'
import { Suspense } from 'react'

import AutomationListView from '@/components/automation/AutomationListView'
import GroupAutomationLinks from '@/components/automation/GroupAutomationLinks'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { PERM } from '@/lib/permissions'

export default function ServerAutomationPage() {
  const serverId = useParams().id as string
  const { title } = useServerPageTitle(serverId, 'automation.title')
  const { hasServerPermission } = useAuth()

  return (
    <AppLayout requiredPermission="server.automation.read" title={title} maxWidth="standard">
      <div className="space-y-5">
        <Suspense fallback={<LoadingSpinner className="py-12" />}>
          <AutomationListView
            serverId={serverId}
            canWrite={hasServerPermission(PERM.AUTOMATION_WRITE, serverId)}
            canExecute={hasServerPermission(PERM.AUTOMATION_EXECUTE, serverId)}
          />
        </Suspense>
        <GroupAutomationLinks serverId={serverId} />
      </div>
    </AppLayout>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Test page for the automations of a server group (/server-groups/[groupId]/automation/test).
 * JA: サーバーグループのオートメーションを試す画面 (/server-groups/[groupId]/automation/test)。
 */
import { Suspense } from 'react'
import AutomationTestView from '@/components/automation/AutomationTestView'
import LoadingSpinner from '@/components/LoadingSpinner'
import { PermissionDenied } from '@/components/PermissionGate'
import ServerGroupPage from '@/components/server/groups/ServerGroupPage'

export default function ServerGroupAutomationTestPage() {
  return (
    <ServerGroupPage tab="automation">
      {({ group }) => (group.automations ? (
        <Suspense fallback={<LoadingSpinner className="py-12" />}>
          <AutomationTestView groupId={group.id} backHref={`/server-groups/${group.id}/automation`} />
        </Suspense>
      ) : <PermissionDenied />)}
    </ServerGroupPage>
  )
}

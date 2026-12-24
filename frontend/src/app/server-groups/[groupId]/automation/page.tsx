'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automations that act on a whole server group (/server-groups/[groupId]/automation).
 * JA: サーバーグループ全体に働くオートメーションの画面 (/server-groups/[groupId]/automation)。
 */
import { Suspense } from 'react'
import AutomationListView from '@/components/automation/AutomationListView'
import LoadingSpinner from '@/components/LoadingSpinner'
import { PermissionDenied } from '@/components/PermissionGate'
import ServerGroupPage from '@/components/server/groups/ServerGroupPage'
import PageIntro from '@/components/ui/PageIntro'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { PERM } from '@/lib/permissions'

export default function ServerGroupAutomationPage() {
  const { t } = useI18n()
  const { hasServerPermission } = useAuth()

  return (
    <ServerGroupPage tab="automation">
      {({ group, servers }) => {
        if (!group.automations) return <PermissionDenied />
        const canWrite = group.automations.can_edit
        const canExecute = canWrite && servers.every((server) => hasServerPermission(PERM.AUTOMATION_EXECUTE, server.id))
        return (
          <div className="space-y-5">
            <PageIntro description={t('automation.group_intro')} />
            <Suspense fallback={<LoadingSpinner className="py-12" />}>
              <AutomationListView groupId={group.id} canWrite={canWrite} canExecute={canExecute} />
            </Suspense>
          </div>
        )
      }}
    </ServerGroupPage>
  )
}

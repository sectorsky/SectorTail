'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automations that span several servers. Those of a single server are kept with that server, so this page links
 *     to them instead of leaving the reader to think that they are gone.
 * JA: 複数のサーバーにまたがるオートメーション。1 台だけのものは各サーバーの画面にあるため、なくなったと
 *     思われないように、ここから移動できるようにする。
 */

import { Suspense } from 'react'
import Link from 'next/link'

import AutomationListView from '@/components/automation/AutomationListView'
import GroupAutomationLinks from '@/components/automation/GroupAutomationLinks'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import PageIntro from '@/components/ui/PageIntro'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerList } from '@/hooks/useServerList'

export default function AdminAutomationPage() {
  const { t } = useI18n()
  const { user } = useAuth()
  const { servers } = useServerList()
  const isAdmin = user?.role === 'admin'

  return (
    <AppLayout requiredPermission="menu.automation.read" title={t('automation.title')} maxWidth="standard">
      <div className="space-y-5">
        <PageIntro description={t('automation.shared_intro')} />
        <Suspense fallback={<LoadingSpinner className="py-12" />}>
          <AutomationListView canWrite={isAdmin} canExecute={isAdmin} />
        </Suspense>
        <GroupAutomationLinks />
        {servers.length > 0 && (
          <SectionCard title={t('automation.per_server_title')}>
            <ul className="flex flex-wrap gap-2.5">
              {servers.map((server) => (
                <li key={server.id} className="min-w-0">
                  <Link href={`/servers/${server.id}/automation`} className="btn-plain inline-flex min-h-11 max-w-full items-center px-4 text-sm">
                    <span className="truncate">{server.display_name || server.name}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </SectionCard>
        )}
      </div>
    </AppLayout>
  )
}

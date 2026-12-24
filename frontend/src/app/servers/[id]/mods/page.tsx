'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server mods, plugins, and world datapacks management page (/servers/[id]/mods).
 * JA: MOD・プラグイン・ワールドデータパック管理を提供するサーバー機能ページ (/servers/[id]/mods)。
 */

import { useState } from 'react'
import { useParams } from 'next/navigation'
import { Package, Layers } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import ModsTabContent from '@/components/server/ModsTabContent'
import DatapacksTabView from '@/components/server/datapacks/DatapacksTabView'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { useServerSummary } from '@/hooks/useServerSummary'

export default function ServerModsPage() {
  const { id: serverId } = useParams() as { id: string }
  const { t } = useI18n()
  const { title: pageTitle } = useServerPageTitle(serverId, 'nav.mods')

  const { hasPermission, hasServerPermission } = useAuth()
  const canRead = hasPermission(PERM.MENU_MODS_READ) && hasServerPermission(PERM.FILE_READ, serverId)
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)
  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const server = useServerSummary(serverId)
  const [chosenTab, setChosenTab] = useState<'mods' | 'datapacks' | null>(null)
  // EN: Vanilla servers cannot load mods, so they open on datapacks. JA: バニラのサーバーは Mod を使えないため、データパックを先に開く。
  const activeTab = chosenTab ?? (server?.server_type?.toLowerCase() === 'vanilla' ? 'datapacks' : 'mods')

  if (!canRead) {
    return (
      <AppLayout title={pageTitle} maxWidth="standard">
        <div className="mx-auto max-w-6xl space-y-6">
          <h2 className="text-2xl font-black text-gray-800 dark:text-white">{t('nav.mods')}</h2>
          <div className="card-puffy p-12 text-center font-bold text-gray-500">{t('common.access_denied')}</div>
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout title={pageTitle} maxWidth="standard">
      <div className="mx-auto max-w-6xl space-y-5">
        <SegmentedTabs
          label={t('mods.view_switch')}
          value={activeTab}
          onChange={setChosenTab}
          options={[
            { key: 'mods', label: t('mods.tab_mods_plugins'), icon: Package },
            { key: 'datapacks', label: t('datapacks.tab_label'), icon: Layers },
          ]}
        />

        {activeTab === 'mods' ? (
          <ModsTabContent
            serverId={serverId}
            canRead={canRead}
            canWrite={canWrite}
            canDelete={canDelete}
          />
        ) : (
          <DatapacksTabView
            serverId={serverId}
            serverVersion={server?.mc_version}
            canWrite={canWrite}
            canDelete={canDelete}
            canConsoleWrite={canConsoleWrite}
          />
        )}
      </div>
    </AppLayout>
  )
}

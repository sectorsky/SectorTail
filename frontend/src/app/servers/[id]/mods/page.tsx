'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server mods, plugins, and world datapacks management page (/servers/[id]/mods).
 * JA: MOD・プラグイン・ワールドデータパック管理を提供するサーバー機能ページ (/servers/[id]/mods)。
 */

import React, { useEffect, useRef, useState } from 'react'
import { useParams } from 'next/navigation'
import { Package, Layers } from 'lucide-react'

import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import ModsTabContent from '@/components/server/ModsTabContent'
import DatapacksTabView from '@/components/server/datapacks/DatapacksTabView'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { serverApi } from '@/lib/api'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'

export default function ServerModsPage() {
  const { id: serverId } = useParams() as { id: string }
  const { t } = useI18n()
  const { title: pageTitle } = useServerPageTitle(serverId, 'nav.mods')

  const { hasPermission, hasServerPermission } = useAuth()
  const canRead = hasPermission(PERM.MENU_MODS_READ) && hasServerPermission(PERM.FILE_READ, serverId)
  const canWrite = hasServerPermission(PERM.FILE_WRITE, serverId)
  const canDelete = hasServerPermission(PERM.FILE_DELETE, serverId)
  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const [serverMeta, setServerMeta] = useState<{ server_type?: string; mc_version?: string } | null>(null)
  const [activeTab, setActiveTab] = useState<'mods' | 'datapacks'>('mods')
  const userToggledRef = useRef(false)

  useEffect(() => {
    if (!canRead || !serverId) return
    let cancelled = false
    serverApi
      .get(serverId)
      .then((res) => {
        if (cancelled) return
        const info = {
          server_type: res.data?.server_type,
          mc_version: res.data?.mc_version,
        }
        setServerMeta(info)
        // EN: Default Vanilla Java servers to the Datapacks tab until the user selects another tab.
        // JA: Vanilla Java サーバーではユーザーが手動切替するまで Datapacks タブを初期表示する。
        if (!userToggledRef.current && String(info.server_type || '').toLowerCase() === 'vanilla') {
          setActiveTab('datapacks')
        }
      })
      .catch(() => {
        // EN: Keep default tab selection when server metadata cannot be retrieved.
        // JA: サーバー詳細取得に失敗した場合は既定タブを維持する。
      })
    return () => {
      cancelled = true
    }
  }, [canRead, serverId])

  const selectTab = (tab: 'mods' | 'datapacks') => {
    userToggledRef.current = true
    setActiveTab(tab)
  }

  if (!canRead) {
    return (
      <AppLayout title={pageTitle} maxWidth="standard">
        <div className="mx-auto max-w-6xl space-y-6">
          <BackButton serverId={serverId} />
          <h2 className="text-2xl font-black text-gray-800 dark:text-white">{t('nav.mods')}</h2>
          <div className="card-puffy p-12 text-center font-bold text-gray-500">{t('common.access_denied')}</div>
        </div>
      </AppLayout>
    )
  }

  return (
    <AppLayout title={pageTitle} maxWidth="standard">
      <div className="mx-auto max-w-6xl space-y-5">
        <BackButton serverId={serverId} />

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="flex items-center gap-2 text-2xl font-black text-gray-800 dark:text-white">
            {activeTab === 'mods' ? (
              <Package className="text-blue-600 dark:text-dream-neon-blue" />
            ) : (
              <Layers className="text-blue-600 dark:text-dream-neon-blue" />
            )}
            <span>{activeTab === 'mods' ? t('nav.mods') : t('datapacks.tab_label')}</span>
          </h2>

          <div className="inline-flex gap-2">
            <button
              type="button"
              onClick={() => selectTab('mods')}
              className={`btn-puffy flex items-center gap-1.5 px-4 py-2 text-xs font-black transition-all ${
                activeTab === 'mods'
                  ? 'text-gray-900 ring-2 ring-blue-500/40 dark:text-dream-bg dark:ring-dream-neon-blue/60'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
            >
              <Package size={15} />
              <span>{t('mods.tab_mods_plugins')}</span>
            </button>
            <button
              type="button"
              onClick={() => selectTab('datapacks')}
              className={`btn-puffy flex items-center gap-1.5 px-4 py-2 text-xs font-black transition-all ${
                activeTab === 'datapacks'
                  ? 'text-gray-900 ring-2 ring-blue-500/40 dark:text-dream-bg dark:ring-dream-neon-blue/60'
                  : 'opacity-70 text-gray-700 dark:text-gray-800'
              }`}
            >
              <Layers size={15} />
              <span>{t('datapacks.tab_label')}</span>
            </button>
          </div>
        </div>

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
            serverVersion={serverMeta?.mc_version}
            canWrite={canWrite}
            canDelete={canDelete}
            canConsoleWrite={canConsoleWrite}
          />
        )}
      </div>
    </AppLayout>
  )
}

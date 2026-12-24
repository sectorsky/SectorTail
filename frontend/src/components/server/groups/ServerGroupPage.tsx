'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frame shared by the pages of one server group: its name, the way back to the list, and the tabs.
 * JA: サーバーグループの各画面に共通の枠。名前、一覧へ戻るリンク、タブを表示する。
 */
import type { ReactNode } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { Boxes, Workflow } from 'lucide-react'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import EmptyState from '@/components/ui/EmptyState'
import TabNav from '@/components/ui/TabNav'
import { useI18n } from '@/contexts/I18nContext'
import { useServerGroup } from '@/hooks/useServerGroup'
import type { ServerGroup } from '@/lib/api/serverGroups'

type GroupState = Omit<ReturnType<typeof useServerGroup>, 'group'> & { group: ServerGroup }

interface ServerGroupPageProps {
  tab: 'members' | 'automation'
  children: (state: GroupState) => ReactNode
}

export default function ServerGroupPage({ tab, children }: ServerGroupPageProps) {
  const { t } = useI18n()
  const groupId = useParams().groupId as string
  const state = useServerGroup(groupId)
  const { group } = state
  const href = `/server-groups/${encodeURIComponent(groupId)}`

  return (
    <AppLayout requiredPermission="menu.servers.read" title={group?.name ?? t('server_groups.title')} maxWidth="wide" back={{ href: '/servers', label: t('servers.title') }}>
      {!state.loaded ? (
        <LoadingSpinner className="py-20" />
      ) : !group ? (
        <EmptyState
          title={t('server_groups.missing')}
          description={t('server_groups.missing_hint')}
          actions={<Link href="/servers" className="btn-plain inline-flex min-h-12 items-center px-5 text-sm">{t('servers.title')}</Link>}
        />
      ) : (
        <div className="space-y-5">
          <TabNav
            label={t('server_groups.tabs', { name: group.name })}
            active={tab}
            items={[
              { key: 'members', label: t('server_groups.members'), icon: Boxes, href },
              { key: 'automation', label: t('automation.title'), icon: Workflow, href: `${href}/automation`, count: group.automations?.total },
            ]}
          />
          {children({ ...state, group })}
        </div>
      )}
    </AppLayout>
  )
}

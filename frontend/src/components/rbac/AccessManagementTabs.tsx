'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tabs across the four access screens, followed by one sentence on what the open screen is for.
 * JA: 「ユーザーと権限」の 4 画面を行き来するタブと、開いている画面の役割を 1 文で示す説明。
 */
import type { ReactNode } from 'react'
import { ShieldCheck, UserCog, UserPlus, Users } from 'lucide-react'
import PageIntro from '@/components/ui/PageIntro'
import TabNav from '@/components/ui/TabNav'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

export type AccessTabKey = 'users' | 'roles' | 'groups' | 'delegation'

const TABS = [
  { key: 'users', permission: 'user.read', icon: Users },
  { key: 'groups', permission: 'group.read', icon: UserPlus },
  { key: 'roles', permission: 'role.read', icon: ShieldCheck },
  { key: 'delegation', permission: 'delegation.read', icon: UserCog },
] as const

export default function AccessManagementTabs({ active, actions }: { active: AccessTabKey; actions?: ReactNode }) {
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()
  const items = TABS.filter((tab) => user?.role === 'admin' || hasPermission(tab.permission))
    .map((tab) => ({ key: tab.key, href: `/admin/${tab.key}`, label: t(`nav.${tab.key}`), icon: tab.icon }))

  return (
    <div className="space-y-5">
      <TabNav items={items} active={active} label={t('rbac.tabs_aria')} />
      <PageIntro description={t(`rbac.guide_${active}`)} actions={actions} />
    </div>
  )
}

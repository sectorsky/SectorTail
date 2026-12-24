'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tabs joining received notifications, the trouble log, and notification rules into one area.
 * JA: 届いた通知・トラブルの記録・通知ルールを 1 つの画面群としてつなぐタブ。
 */
import { NOTICE_TABS, canViewNavItem, type NoticeTabKey } from '@/components/layout/navConfig'
import TabNav from '@/components/ui/TabNav'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

export default function NoticeTabs({ active }: { active: NoticeTabKey }) {
  const { user, hasPermission } = useAuth()
  const { t } = useI18n()
  const items = NOTICE_TABS.filter((tab) => canViewNavItem(tab, user?.role === 'admin', hasPermission))
  if (items.length < 2) return null
  return (
    <TabNav
      label={t('nav.notices')}
      active={active}
      items={items.map((tab) => ({ key: tab.key, href: tab.href, label: t(tab.labelKey), icon: tab.icon }))}
    />
  )
}

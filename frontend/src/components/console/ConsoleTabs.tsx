'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Switches between the live console and saved logs, which share one tab of the server.
 * JA: サーバー内の同じタブに含まれる、「いま」のコンソールと「過去のログ」を切り替える。
 */
import { FileText, Terminal } from 'lucide-react'
import { serverHref } from '@/components/layout/navConfig'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'

export default function ConsoleTabs({ serverId, active }: { serverId: string; active: 'live' | 'logs' }) {
  const { t } = useI18n()
  return (
    <SegmentedTabs
      size="small"
      label={t('server_tabs.console')}
      value={active}
      options={[
        { key: 'live', label: t('console.tab_live'), icon: Terminal, href: serverHref(serverId, '/console') },
        { key: 'logs', label: t('server_tabs.logs'), icon: FileText, href: serverHref(serverId, '/logs') },
      ]}
      className="w-full sm:w-auto"
    />
  )
}

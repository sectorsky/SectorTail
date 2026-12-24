'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings tab bar with a dot on every tab that has unsaved changes.
 * JA: 未保存の変更があるタブに印を付ける、サーバー設定のタブバー。
 */

import { Cpu, Globe, KeyRound, ShieldAlert, Sliders, Zap } from 'lucide-react'
import SectionNav from '@/components/ui/SectionNav'
import { useI18n } from '@/contexts/I18nContext'
import {
  SERVER_SETTINGS_TABS,
  ServerSettingsDirtyMap,
  ServerSettingsTabId,
} from '@/lib/serverSettings'

interface Props {
  activeTab: ServerSettingsTabId
  dirtyMap: ServerSettingsDirtyMap
  onSelectTab: (tab: ServerSettingsTabId) => void
}

const TAB_ICONS: Record<ServerSettingsTabId, typeof Zap> = {
  general: Zap,
  runtime: Cpu,
  properties: Sliders,
  world: Globe,
  integrations: KeyRound,
  maintenance: ShieldAlert,
}

export default function ServerSettingsTabBar({
  activeTab,
  dirtyMap,
  onSelectTab,
}: Props) {
  const { t } = useI18n()
  return (
    <SectionNav
      fit="medium"
      label={t('server_settings.tabs_aria_label')}
      active={activeTab}
      onSelect={(key) => onSelectTab(key as ServerSettingsTabId)}
      items={SERVER_SETTINGS_TABS.map((tab) => ({
        key: tab.id,
        label: t(tab.labelKey),
        icon: TAB_ICONS[tab.id],
        mark: dirtyMap[tab.id] ? t('server_settings.tab_unsaved_badge') : undefined,
      }))}
    />
  )
}

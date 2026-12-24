'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings tab bar with a dot on every tab that has unsaved changes.
 * JA: 未保存の変更があるタブに印を付ける、サーバー設定のタブバー。
 */

import { Cpu, Globe, KeyRound, ShieldAlert, Sliders, Zap } from 'lucide-react'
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
    <div className="space-y-4">
      {/* EN: Horizontal scrollable pill tablist synchronizing with URL query parameter (?tab=).
          JA: モバイル横スクロール対応のパステルピル型タブリスト（URL ?tab= と同期）。 */}
      <div
        role="tablist"
        aria-label={t('server_settings.tabs_aria_label')}
        className="flex gap-2 p-1.5 rounded-2xl bg-white/70 dark:bg-dream-surface/70 border border-pastel-blue/30 dark:border-dream-border shadow-sm overflow-x-auto max-w-full lg:w-fit custom-scrollbar"
      >
        {SERVER_SETTINGS_TABS.map((tab) => {
          const Icon = TAB_ICONS[tab.id]
          const isActive = activeTab === tab.id
          const isDirty = dirtyMap[tab.id]
          const tabLabel = t(tab.labelKey)

          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-label={
                isDirty
                  ? t('server_settings.tab_unsaved_aria', { tab: tabLabel })
                  : tabLabel
              }
              onClick={() => onSelectTab(tab.id)}
              className={`relative px-3.5 py-2 rounded-xl text-xs sm:text-sm font-bold whitespace-nowrap transition-all flex items-center gap-1.5 shrink-0 cursor-pointer ${
                isActive
                  ? 'bg-pastel-blue text-gray-800 dark:text-dream-bg shadow-btn'
                  : 'text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/15 dark:hover:bg-dream-bg/60 hover:text-gray-800 dark:hover:text-white'
              }`}
            >
              <Icon size={15} className={isActive ? 'text-gray-800 dark:text-dream-bg' : 'text-pastel-blue dark:text-dream-neon-blue'} />
              <span>{tabLabel}</span>
              {isDirty && (
                <span
                  title={t('server_settings.tab_unsaved_badge')}
                  className="w-2 h-2 rounded-full bg-pastel-pink dark:bg-dream-neon-pink ring-2 ring-white dark:ring-dream-surface animate-pulse"
                />
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

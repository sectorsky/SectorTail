'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server context header and accessible pill tab bar with per-tab unsaved indicators.
 * JA: サーバー概要ヘッダーおよびタブ別未保存ドットを備えたアクセシブルなタブバーコンポーネント。
 */

import { Cpu, Globe, KeyRound, ShieldAlert, Sliders, Zap } from 'lucide-react'
import ServerIcon from '@/components/server/ServerIcon'
import { useI18n } from '@/contexts/I18nContext'
import {
  SERVER_SETTINGS_TABS,
  ServerSettingsDirtyMap,
  ServerSettingsTabId,
} from '@/lib/serverSettings'
import { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  activeTab: ServerSettingsTabId
  dirtyMap: ServerSettingsDirtyMap
  iconRefreshKey: number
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

const STATUS_BADGE_CLASSES: Record<string, string> = {
  running: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
  stopped: 'bg-gray-100 text-gray-600 dark:bg-dream-surface dark:text-gray-300',
  starting: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400',
  stopping: 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400',
  crashed: 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400',
  lost: 'bg-purple-100 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400',
}

export default function ServerSettingsTabBar({
  server,
  activeTab,
  dirtyMap,
  iconRefreshKey,
  onSelectTab,
}: Props) {
  const { t } = useI18n()
  const serverTypeLabel = t(`server.type.${server.server_type}`) || server.server_type
  const statusClass = STATUS_BADGE_CLASSES[server.status] ?? STATUS_BADGE_CLASSES.stopped
  const statusLabel = t(`server.status.${server.status}`) || server.status

  return (
    <div className="space-y-4">
      {/* EN: Compact server identity header kept visible above all settings categories.
          JA: すべての設定タブ上部に表示するコンパクトなサーバー識別ヘッダー。 */}
      <div className="card-puffy px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3.5 min-w-0">
          <ServerIcon
            server={server}
            size={48}
            refreshKey={iconRefreshKey}
            className="rounded-2xl shrink-0"
          />
          <div className="min-w-0">
            <h1 className="font-black text-gray-800 dark:text-white text-lg sm:text-xl truncate">
              {server.display_name || server.name}
            </h1>
            <p className="text-xs text-gray-500 dark:text-gray-400 font-mono truncate">
              {server.name} · {serverTypeLabel}
              {server.server_type === 'bedrock'
                ? (() => {
                    const bedrockVer = server.bedrock_version || server.mc_version
                    return bedrockVer ? ` · v${bedrockVer}` : ''
                  })()
                : server.mc_version
                  ? ` · ${server.mc_version}`
                  : ''}
              {' · '}:{server.port}
            </p>
          </div>
        </div>
        <span
          className={`self-start sm:self-auto text-xs font-bold px-3 py-1 rounded-full inline-flex items-center gap-1.5 shrink-0 ${statusClass}`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              server.status === 'running' || server.status === 'crashed'
                ? 'bg-current animate-pulse'
                : 'bg-current'
            }`}
          />
          {statusLabel}
        </span>
      </div>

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

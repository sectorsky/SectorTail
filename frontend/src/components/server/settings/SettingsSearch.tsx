'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search box above the settings tabs. Choosing a result opens its tab and jumps to the setting.
 * JA: 設定のタブの上に置く検索欄。結果を選ぶと、そのタブを開いて設定の位置まで移動する。
 */
import { useSettingFocus } from '@/components/server/settings/SettingFocus'
import SettingsSearchBox from '@/components/ui/SettingsSearchBox'
import { useI18n } from '@/contexts/I18nContext'
import { SERVER_SETTINGS_TABS, type ServerSettingsTabId } from '@/lib/serverSettings'
import { searchSettings } from '@/lib/serverSettingsIndex'

interface Props {
  serverType: string
  onOpenTab: (tab: ServerSettingsTabId) => void
}

export default function SettingsSearch({ serverType, onOpenTab }: Props) {
  const { t } = useI18n()
  const { focusSetting } = useSettingFocus()
  return (
    <SettingsSearchBox
      placeholder={t('server_settings.search_placeholder')}
      search={(query) => searchSettings(query, serverType, t)}
      placeOf={(entry) => t(SERVER_SETTINGS_TABS.find((tab) => tab.id === entry.tab)!.labelKey)}
      onChoose={(entry) => {
        onOpenTab(entry.tab)
        focusSetting(entry.id)
      }}
    />
  )
}

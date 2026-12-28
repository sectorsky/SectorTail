'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Search box of the shared settings. A result opens its tab, or the other page that holds the setting.
 * JA: 全体の設定の検索欄。結果を選ぶと、そのタブか、設定を置いている別の画面を開く。
 */
import { useRouter } from 'next/navigation'
import { useSettingFocus } from '@/components/server/settings/SettingFocus'
import SettingsSearchBox from '@/components/ui/SettingsSearchBox'
import { useI18n } from '@/contexts/I18nContext'
import { OTHER_PAGES, searchAdminSettings, TAB_LABEL_KEYS, type AdminSettingEntry, type AdminSettingsTab } from '@/lib/adminSettingsIndex'

export default function AdminSettingsSearch({ onOpenTab }: { onOpenTab: (tab: AdminSettingsTab) => void }) {
  const { t } = useI18n()
  const router = useRouter()
  const { focusSetting } = useSettingFocus()

  const choose = (entry: AdminSettingEntry) => {
    if (entry.place === 'security' || entry.place === 'logs') {
      router.push(`${OTHER_PAGES[entry.place].href}#${entry.id}`)
      return
    }
    onOpenTab(entry.place)
    focusSetting(entry.id)
  }

  return (
    <SettingsSearchBox
      placeholder={t('settings.search_placeholder')}
      search={(query) => searchAdminSettings(query, t)}
      placeOf={({ place }) => t(place === 'security' || place === 'logs' ? OTHER_PAGES[place].labelKey : TAB_LABEL_KEYS[place])}
      onChoose={choose}
    />
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Entry page to every setting (/settings), grouped by purpose and limited to what the user may open.
 * JA: すべての設定の入口となる画面 (/settings)。目的別にまとめ、ユーザーが開ける項目だけを表示する。
 */
import { useMemo, useState } from 'react'
import { Info, Languages, LogOut, Rocket, Search } from 'lucide-react'
import AboutAppModal from '@/components/about/AboutAppModal'
import AppLayout from '@/components/layout/AppLayout'
import { useAppShell } from '@/components/layout/AppShell'
import { visibleSettingsGroups, type SettingsGroupKey } from '@/components/layout/navConfig'
import SettingsHubEntry, { type SettingsHubItem } from '@/components/settings/SettingsHubEntry'
import PageIntro from '@/components/ui/PageIntro'
import Switch from '@/components/ui/Switch'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useSystemUpdateCheck } from '@/hooks/useSystemUpdateCheck'
import { useUiPreferences } from '@/hooks/useUiPreferences'

function SettingsHub() {
  const { t } = useI18n()
  const { user, logout, hasPermission } = useAuth()
  const shell = useAppShell()
  const { preferences, update } = useUiPreferences()
  const { info: updateInfo } = useSystemUpdateCheck()
  const [query, setQuery] = useState('')
  const [aboutOpen, setAboutOpen] = useState(false)
  const isAdmin = user?.role === 'admin'

  const groups = useMemo(() => {
    const extras: Partial<Record<SettingsGroupKey, SettingsHubItem[]>> = {
      personal: [
        { key: 'account', label: t('settings_hub.account'), description: t('settings_hub.desc_account'), icon: Languages, onSelect: () => shell?.openAccountSettings() },
      ],
      app: isAdmin
        ? [{ key: 'guide', label: t('settings_hub.guide'), description: t('settings_hub.desc_guide'), icon: Rocket, onSelect: () => shell?.openSetupGuide() }]
        : [],
      about: [{ key: 'about', label: t('nav.about'), description: t('settings_hub.desc_about'), icon: Info, onSelect: () => setAboutOpen(true) }],
    }
    const needle = query.trim().toLowerCase()
    return visibleSettingsGroups(isAdmin, hasPermission)
      .map((group) => ({
        key: group.key,
        label: t(group.labelKey),
        items: [
          ...(group.key === 'personal' ? (extras.personal ?? []) : []),
          ...group.items.map<SettingsHubItem>((item) => ({
            key: item.href,
            label: t(item.labelKey),
            description: item.descKey ? t(item.descKey) : '',
            icon: item.icon,
            href: item.href,
            badge: item.href === '/admin/update' && updateInfo?.has_update ? t('update.badge_available') : undefined,
          })),
          ...(group.key === 'personal' ? [] : (extras[group.key] ?? [])),
        ].filter((item) => !needle || `${item.label} ${item.description}`.toLowerCase().includes(needle)),
      }))
      .filter((group) => group.items.length > 0)
  }, [hasPermission, isAdmin, query, shell, t, updateInfo?.has_update])

  return (
    <div className="space-y-7">
      <PageIntro description={t('settings_hub.description')} />
      <label className="relative block max-w-xl">
        <span className="sr-only">{t('settings_hub.search')}</span>
        <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t('settings_hub.search')}
          className="w-full rounded-2xl border-2 border-pastel-blue/50 bg-white py-3 pl-11 pr-4 text-base font-semibold dark:border-dream-border dark:bg-dream-surface"
        />
      </label>

      {groups.length === 0 && <p className="text-sm font-bold text-gray-500 dark:text-gray-300">{t('settings_hub.no_match')}</p>}

      {groups.map((group) => (
        <section key={group.key} aria-labelledby={`settings-${group.key}`} className="space-y-3">
          <h2 id={`settings-${group.key}`} className="text-lg font-black text-gray-800 dark:text-white">{group.label}</h2>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {group.items.map((item) => (
              <li key={item.key}>
                <SettingsHubEntry item={item} />
              </li>
            ))}
          </ul>
          {group.key === 'personal' && !query.trim() && (
            <div className="card-puffy flex flex-wrap items-center justify-between gap-4 p-4 sm:p-5">
              <Switch
                checked={preferences.advanced_open}
                onChange={(checked) => void update({ advanced_open: checked })}
                label={t('ui.advanced_open_label')}
                description={t('ui.advanced_open_desc')}
              />
            </div>
          )}
        </section>
      ))}

      <button type="button" onClick={() => void logout()} className="btn-plain inline-flex items-center gap-2 text-sm">
        <LogOut size={17} aria-hidden="true" />
        {t('nav.logout')}
      </button>
      <AboutAppModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
    </div>
  )
}

export default function SettingsPage() {
  const { t } = useI18n()
  return (
    <AppLayout title={t('nav.settings_hub')} maxWidth="standard">
      <SettingsHub />
    </AppLayout>
  )
}

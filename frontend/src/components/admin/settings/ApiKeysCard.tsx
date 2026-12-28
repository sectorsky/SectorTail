'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Keys that let SectorTail use CurseForge and GitHub.
 * JA: SectorTail が CurseForge と GitHub を使うためのキー。
 */
import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import { AdvancedSettings } from '@/components/server/settings/SettingFocus'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'

export default function ApiKeysCard() {
  const { t } = useI18n()
  return (
    <SectionCard title={t('settings.api_keys_section')} description={t('settings.api_keys_desc')}>
      <RuntimeSettingField name="CURSEFORGE_API_KEY" />
      <AdvancedSettings ids={['GITHUB_TOKEN']} contents={[t('runtime_settings.fields.GITHUB_TOKEN.label')]}>
        <RuntimeSettingField name="GITHUB_TOKEN" />
      </AdvancedSettings>
    </SectionCard>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Limits and waiting times for transfers, downloads, and updates. The defaults suit almost everyone.
 * JA: 送信・ダウンロード・更新の上限と待ち時間。ほとんどの場合は初期値のままでよい。
 */
import RuntimeSettingField from '@/components/admin/settings/RuntimeSettingField'
import { AdvancedSettings } from '@/components/server/settings/SettingFocus'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'

const GROUPS = [
  {
    titleKey: 'settings.limits_transfer',
    names: [
      'IMPORT_MAX_EXTRACT_BYTES', 'IMPORT_MAX_ENTRIES', 'IMPORT_CHUNK_SIZE_BYTES', 'IMPORT_FOLDER_PARALLEL', 'IMPORT_INTERRUPT_MINUTES',
      'IMPORT_COMPLETED_RETENTION_DAYS', 'IMPORT_MAX_COMPRESSION_RATIO', 'IMPORT_DECLARE_TOLERANCE_PERCENT', 'IMPORT_PORT_SCAN_LIMIT', 'IMPORT_GC_INTERVAL_SECONDS',
    ],
  },
  {
    titleKey: 'settings.limits_download',
    names: ['SERVER_DOWNLOAD_TOTAL_TIMEOUT_SECONDS', 'SERVER_DOWNLOAD_STALL_TIMEOUT_SECONDS', 'SERVER_DOWNLOAD_CONNECT_TIMEOUT_SECONDS', 'UPDATE_CHECK_CACHE_TTL', 'UPDATE_MAX_ZIP_SIZE_MB'],
  },
]
const NAMES_IN_HEADING = 3

export default function LimitsCard() {
  const { t } = useI18n()
  return (
    <SectionCard title={t('settings.limits_section')} description={t('settings.limits_desc')}>
      {GROUPS.map(({ titleKey, names }) => (
        <AdvancedSettings key={titleKey} title={t(titleKey)} ids={names} contents={[...names.slice(0, NAMES_IN_HEADING).map((name) => t(`runtime_settings.fields.${name}.label`)), t('settings.limits_more')]}>
          <div className="grid gap-5 md:grid-cols-2">
            {names.map((name) => <RuntimeSettingField key={name} name={name} />)}
          </div>
        </AdvancedSettings>
      ))}
    </SectionCard>
  )
}

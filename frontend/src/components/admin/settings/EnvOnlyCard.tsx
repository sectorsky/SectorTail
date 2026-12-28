'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Settings that only the .env file can change, grouped by the reason.
 * JA: .env ファイルでだけ変えられる設定を、理由ごとにまとめて示す。
 */
import { AdvancedSettings, Setting } from '@/components/server/settings/SettingFocus'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { EnvEntry } from '@/hooks/useAdminSettings'

const REASONS = ['startup', 'frontend', 'storage', 'security', 'update_source', 'recovery'] as const

export default function EnvOnlyCard({ entries }: { entries: EnvEntry[] }) {
  const { t } = useI18n()
  const groups = REASONS.map((reason) => ({ reason, rows: entries.filter((entry) => entry.reason === reason) })).filter(({ rows }) => rows.length > 0)
  return (
    <SectionCard title={t('settings.env_section')} description={t('settings.env_desc')}>
      <Setting id="env_only">
        {groups.length === 0 ? <p className="text-sm text-gray-600 dark:text-gray-300">{t('settings.env_unavailable')}</p> : (
          <AdvancedSettings ids={['env_only']} title={t('settings.env_list_title')} contents={groups.map(({ reason }) => t(`settings.env_reasons.${reason}.title`))}>
            {groups.map(({ reason, rows }) => (
              <section key={reason}>
                <h3 className="text-sm font-bold text-gray-800 dark:text-white">{t(`settings.env_reasons.${reason}.title`)}</h3>
                <p className="mt-0.5 text-sm text-gray-600 dark:text-gray-300">{t(`settings.env_reasons.${reason}.desc`)}</p>
                <ul className="mt-2 divide-y divide-pastel-blue/25 rounded-2xl border border-line bg-white dark:divide-dream-border dark:bg-dream-surface">
                  {rows.map((row) => (
                    <li key={row.key} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-0.5 px-4 py-2 font-mono text-sm">
                      <span className="min-w-0 break-all text-gray-800 dark:text-white">{row.key}</span>
                      {!row.masked && <span className="min-w-0 break-all text-gray-600 dark:text-gray-300">{row.value}</span>}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </AdvancedSettings>
        )}
      </Setting>
    </SectionCard>
  )
}

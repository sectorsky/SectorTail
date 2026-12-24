'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: "While you were away": for each server, whether it was played, saved, or stopped by an error.
 * JA: 「留守のあいだの記録」。サーバーごとに、遊ばれたか、保存されたか、エラーで止まったかを伝える。
 */
import Link from 'next/link'
import { Archive, ArchiveX, Moon, ServerCrash, Users } from 'lucide-react'
import SectionCard from '@/components/ui/SectionCard'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import type { DashboardAwayDigest, DashboardAwayDigestServer } from '@/types'

function events(row: DashboardAwayDigestServer, t: (key: string, params?: Record<string, string | number>) => string) {
  const minutes = Math.round(row.played_minutes ?? 0)
  const played = minutes >= 60
    ? t('home.away_played_hours', { hours: Math.floor(minutes / 60), minutes: minutes % 60, peak: row.peak_players ?? 0 })
    : t('home.away_played', { minutes, peak: row.peak_players ?? 0 })
  return [
    { key: 'crashes', show: row.crashes, icon: ServerCrash, tone: 'text-red-600 dark:text-red-300', text: t('home.away_crashes', { count: row.crashes ?? 0 }) },
    { key: 'failed', show: row.failed_backups, icon: ArchiveX, tone: 'text-red-600 dark:text-red-300', text: t('home.away_failed_backups', { count: row.failed_backups ?? 0 }) },
    { key: 'played', show: minutes, icon: Users, tone: 'text-gray-700 dark:text-gray-200', text: played },
    { key: 'backups', show: row.backups, icon: Archive, tone: 'text-gray-700 dark:text-gray-200', text: t('home.away_backups', { count: row.backups ?? 0 }) },
  ].filter((item) => item.show)
}

export default function AwayDigestWidget({ data }: { data?: DashboardAwayDigest }) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const rows = (data?.servers ?? []).map((row) => ({ row, items: events(row, t) })).filter(({ items }) => items.length > 0)
  return (
    <SectionCard title={t('dashboard.widget_away_digest')} icon={Moon} description={data ? t('home.away_since', { time: formatDateTZ(data.since, { second: undefined }) }) : undefined}>
      {rows.length === 0 ? (
        <p className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('home.away_nothing')}</p>
      ) : (
        <ul className="space-y-2.5">
          {rows.map(({ row, items }) => (
            <li key={row.server_id} className="rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
              <Link href={`/servers/${row.server_id}`} className="text-base font-extrabold text-gray-800 hover:underline dark:text-white">{row.display_name}</Link>
              <ul className="mt-1.5 space-y-1">
                {items.map(({ key, icon: Icon, tone, text }) => (
                  <li key={key} className={`flex items-start gap-2 text-sm font-semibold ${tone}`}>
                    <Icon size={16} aria-hidden="true" className="mt-1 shrink-0" /> {text}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </SectionCard>
  )
}

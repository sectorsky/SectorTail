'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dashboard widget summarizing upcoming enabled schedules and per-server backup freshness/status.
 * JA: 次回実行予定スケジュールとサーバーごとのバックアップ最新状態・要更新警告を表示するウィジェット。
 */

import { useState } from 'react'
import Link from 'next/link'
import { CalendarClock, HardDriveDownload, Lock, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { langToBcp47 } from '@/lib/utils'
import { DashboardBackupScheduleData } from '@/types'

interface BackupScheduleWidgetProps {
  data?: DashboardBackupScheduleData
}

function formatBytes(bytes: number): string {
  if (bytes <= 0) return '0 B'
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

/**
 * EN: Render switchable tabs for queued schedule runs and server backup health.
 * JA: 次回スケジュール一覧タブとサーバー別バックアップ健全性タブを切り替えて表示する。
 */
export default function BackupScheduleWidget({ data }: BackupScheduleWidgetProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [tab, setTab] = useState<'schedules' | 'backups'>('schedules')

  const schedules = data?.upcoming_schedules ?? []
  const backups = data?.backup_health ?? []

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <CalendarClock size={18} className="text-blue-500 dark:text-dream-neon-blue" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_backup_schedule')}
          </h2>
        </div>

        <div className="inline-flex rounded-xl p-1 bg-pastel-blue/15 dark:bg-dream-bg/80 border border-pastel-blue/30 dark:border-dream-border">
          <button
            type="button"
            onClick={() => setTab('schedules')}
            className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors ${
              tab === 'schedules'
                ? 'bg-white dark:bg-dream-surface text-gray-800 dark:text-white shadow-xs'
                : 'text-gray-500 dark:text-gray-400'
            }`}
          >
            {t('dashboard.tab_schedules')}
          </button>
          <button
            type="button"
            onClick={() => setTab('backups')}
            className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors ${
              tab === 'backups'
                ? 'bg-white dark:bg-dream-surface text-gray-800 dark:text-white shadow-xs'
                : 'text-gray-500 dark:text-gray-400'
            }`}
          >
            {t('dashboard.tab_backups')}
          </button>
        </div>
      </div>

      {tab === 'schedules' ? (
        schedules.length === 0 ? (
          <p className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
            {t('dashboard.no_upcoming_schedules')}
          </p>
        ) : (
          <div className="space-y-2">
            {schedules.map((item) => {
              const targetHref = item.server_id
                ? `/servers/${item.server_id}/automation`
                : '/admin/automation'
              const tsMs = Date.parse(item.next_run_at)
              const timeLabel = Number.isFinite(tsMs)
                ? formatEpochInTz(tsMs, timezone, locale, true)
                : item.next_run_at
              return (
                <Link
                  key={item.profile_id}
                  href={targetHref}
                  className="flex items-center justify-between gap-2 p-3 rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg/60 border border-pastel-blue/25 dark:border-dream-border hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-gray-800 dark:text-white truncate">
                      {item.name}
                    </p>
                    <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 truncate">
                      {item.server_name || t('dashboard.triage_global_scope')}
                    </p>
                  </div>
                  <span className="text-xs font-black text-blue-600 dark:text-dream-neon-blue shrink-0">
                    {timeLabel}
                  </span>
                </Link>
              )
            })}
          </div>
        )
      ) : backups.length === 0 ? (
        <p className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
          {t('dashboard.no_backup_servers')}
        </p>
      ) : (
        <div className="space-y-2">
          {backups.map((item) => {
            const bkMs = item.last_backup_at ? Date.parse(item.last_backup_at) : NaN
            const bkTime = Number.isFinite(bkMs)
              ? formatEpochInTz(bkMs, timezone, locale, true)
              : t('dashboard.backup_never')
            const isFailed = item.last_status === 'failed'
            const badgeText = isFailed
              ? t('dashboard.backup_failed')
              : item.stale
                ? t('dashboard.backup_stale')
                : t('dashboard.backup_ok')
            const badgeTone = isFailed
              ? 'bg-red-100 text-red-700 dark:bg-red-900/35 dark:text-red-300'
              : item.stale
                ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/35 dark:text-dream-neon-yellow'
                : 'bg-green-100 text-green-700 dark:bg-green-900/35 dark:text-dream-neon-green'

            return (
              <Link
                key={item.server_id}
                href={`/servers/${item.server_id}/backup`}
                className="flex items-center justify-between gap-2 p-3 rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg/60 border border-pastel-blue/25 dark:border-dream-border hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    {isFailed ? (
                      <ShieldAlert size={14} className="text-red-500 dark:text-red-400 shrink-0" />
                    ) : item.stale ? (
                      <ShieldAlert size={14} className="text-amber-500 dark:text-dream-neon-yellow shrink-0" />
                    ) : (
                      <ShieldCheck size={14} className="text-green-500 dark:text-dream-neon-green shrink-0" />
                    )}
                    <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                      {item.display_name || item.name}
                    </span>
                    {item.is_encrypted && (
                      <Lock size={12} className="text-purple-500 dark:text-dream-neon-purple shrink-0" />
                    )}
                  </div>
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mt-0.5">
                    {bkTime} {item.size_bytes > 0 ? `· ${formatBytes(item.size_bytes)}` : ''}
                  </p>
                </div>
                <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold shrink-0 ${badgeTone}`}>
                  <HardDriveDownload size={11} />
                  {badgeText}
                </span>
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}

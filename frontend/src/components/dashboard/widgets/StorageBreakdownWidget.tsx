'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Disk storage usage breakdown widget displaying system categories or scoped per-server sizes.
 * JA: システム領域別（管理者）または許可サーバー別（一般ユーザー）のストレージ使用内訳を表示するウィジェット。
 */

import Link from 'next/link'
import { ExternalLink, HardDrive } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardStorageBreakdownData } from '@/types'

interface StorageBreakdownWidgetProps {
  data?: DashboardStorageBreakdownData
}

function formatGbMb(bytes: number): string {
  if (bytes <= 0) return '0 MB'
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
  return `${Math.max(1, Math.round(bytes / 1024 / 1024))} MB`
}

/**
 * EN: Render proportional disk consumption bar and top consumer servers.
 * JA: ディスク容量のカテゴリ内訳バーおよび容量消費上位サーバー一覧を描画する。
 */
export default function StorageBreakdownWidget({ data }: StorageBreakdownWidgetProps) {
  const { t } = useI18n()
  const rawTotalBytes = data?.total_bytes ?? 0
  const totalBytes = Math.max(rawTotalBytes, 1)
  const serversBytes = data?.servers_bytes ?? 0
  const backupsBytes = data?.backups_bytes ?? 0
  const logsBytes = data?.logs_bytes ?? 0
  const isGlobal = data?.scope === 'global'
  const topServers = data?.top_servers ?? []

  const serverPct = rawTotalBytes > 0 ? Math.round((serversBytes / totalBytes) * 100) : 0
  const backupPct = rawTotalBytes > 0 && isGlobal ? Math.round((backupsBytes / totalBytes) * 100) : 0
  const logPct = rawTotalBytes > 0 && isGlobal ? Math.max(0, 100 - serverPct - backupPct) : 0

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <HardDrive size={18} className="text-emerald-500 dark:text-dream-neon-green" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_storage_breakdown')}
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-black text-gray-600 dark:text-gray-300">
            {formatGbMb(data?.total_bytes ?? 0)}
          </span>
          <Link
            href="/files"
            className="inline-flex items-center gap-1 text-xs font-bold text-emerald-600 dark:text-dream-neon-green hover:underline"
          >
            <span>{t('dashboard.open_files')}</span>
            <ExternalLink size={11} />
          </Link>
        </div>
      </div>

      <p className="text-xs font-bold text-gray-500 dark:text-gray-400">
        {isGlobal ? t('dashboard.storage_scope_global') : t('dashboard.storage_scope_scoped')}
      </p>

      <div className="space-y-2">
        <div className="h-3 w-full rounded-full overflow-hidden flex bg-gray-100 dark:bg-dream-bg">
          <div
            style={{ width: `${serverPct}%` }}
            className="h-full bg-pastel-blue dark:bg-dream-neon-blue transition-all"
          />
          {isGlobal && (
            <>
              <div
                style={{ width: `${backupPct}%` }}
                className="h-full bg-pastel-purple dark:bg-dream-neon-purple transition-all"
              />
              <div
                style={{ width: `${logPct}%` }}
                className="h-full bg-pastel-pink dark:bg-dream-neon-pink transition-all"
              />
            </>
          )}
        </div>

        <div className="flex items-center gap-4 flex-wrap text-xs font-bold text-gray-600 dark:text-gray-300">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-pastel-blue dark:bg-dream-neon-blue" />
            {t('dashboard.storage_servers')}: {formatGbMb(serversBytes)}
          </span>
          {isGlobal && (
            <>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-pastel-purple dark:bg-dream-neon-purple" />
                {t('dashboard.storage_backups')}: {formatGbMb(backupsBytes)}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-pastel-pink dark:bg-dream-neon-pink" />
                {t('dashboard.storage_logs')}: {formatGbMb(logsBytes)}
              </span>
            </>
          )}
        </div>
      </div>

      <div className="space-y-1.5 pt-1">
        <p className="text-xs font-extrabold text-gray-500 dark:text-gray-400">
          {t('dashboard.storage_top_servers')}
        </p>
        {topServers.length === 0 ? (
          <p className="text-xs font-semibold text-gray-400 py-2">{t('dashboard.storage_empty')}</p>
        ) : (
          topServers.map((srv) => (
            <Link
              key={srv.server_id}
              href={`/servers/${srv.server_id}/files`}
              className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-pastel-green/10 dark:bg-dream-bg/60 border border-pastel-green/30 dark:border-dream-border hover:bg-pastel-green/20 dark:hover:bg-dream-surface transition-colors text-xs"
            >
              <span className="font-bold text-gray-700 dark:text-gray-200 truncate">
                {srv.display_name || srv.name}
              </span>
              <span className="font-black text-gray-600 dark:text-dream-neon-green shrink-0">
                {formatGbMb(srv.size_bytes)}
              </span>
            </Link>
          ))
        )}
      </div>
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dashboard widget summarizing Discord bot counts, admin-only SFTP/Java runtimes, and host environment posture.
 * JA: Discord Bot 稼働数・管理者向け SFTP / Java 状態・ホスト環境（OS・稼働時間・CPU 制御）を表示するウィジェット。
 */

import { Cpu, Globe, MessageSquare, Shield } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { formatDuration } from '@/lib/metricsFormat'
import { DashboardServicesHostData } from '@/types'

interface ServicesHostWidgetProps {
  data?: DashboardServicesHostData
}

/**
 * EN: Render integrated service availability and host runtime telemetry cards.
 * JA: 連携サービス稼働状態およびホストシステム基盤メトリクスの一覧を描画する。
 */
export default function ServicesHostWidget({ data }: ServicesHostWidgetProps) {
  const { t } = useI18n()
  const uptimeText = formatDuration(data?.uptime_seconds, t)

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Shield size={18} className="text-blue-500 dark:text-dream-neon-blue" />
        <h2 className="font-black text-base text-gray-800 dark:text-white">
          {t('dashboard.widget_services_host')}
        </h2>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="p-3 rounded-2xl bg-pastel-blue/15 dark:bg-dream-bg/60 border border-pastel-blue/30 dark:border-dream-border space-y-1">
          <div className="flex items-center gap-1.5 text-xs font-bold text-gray-500 dark:text-gray-400">
            <MessageSquare size={13} className="text-blue-500 dark:text-dream-neon-blue" />
            <span>{t('dashboard.service_discord')}</span>
          </div>
          <p className="text-sm font-black text-gray-800 dark:text-white">
            {t('dashboard.service_discord_detail', {
              running: data?.discord_running ?? 0,
              configured: data?.discord_configured ?? 0,
            })}
          </p>
        </div>

        <div className="p-3 rounded-2xl bg-pastel-purple/15 dark:bg-dream-bg/60 border border-pastel-purple/30 dark:border-dream-border space-y-1">
          <div className="flex items-center gap-1.5 text-xs font-bold text-gray-500 dark:text-gray-400">
            <Globe size={13} className="text-purple-500 dark:text-dream-neon-purple" />
            <span>{t('dashboard.host_os')} / {t('dashboard.uptime')}</span>
          </div>
          <p className="text-sm font-black text-gray-800 dark:text-white truncate">
            {data?.host_os || '—'} · {uptimeText}
          </p>
        </div>

        {data?.sftp && (
          <div className="p-3 rounded-2xl bg-pastel-green/15 dark:bg-dream-bg/60 border border-pastel-green/35 dark:border-dream-border space-y-1">
            <span className="text-xs font-bold text-gray-500 dark:text-gray-400">
              {t('dashboard.service_sftp')}
            </span>
            <p className="text-sm font-black text-gray-800 dark:text-white">
              {data.sftp.running ? t('dashboard.service_running') : t('dashboard.service_stopped')}
              {data.sftp.port ? ` (:${data.sftp.port})` : ''}
            </p>
          </div>
        )}

        {typeof data?.java_count === 'number' ? (
          <div className="p-3 rounded-2xl bg-pastel-pink/15 dark:bg-dream-bg/60 border border-pastel-pink/35 dark:border-dream-border space-y-1">
            <span className="text-xs font-bold text-gray-500 dark:text-gray-400">
              {t('dashboard.service_java')}
            </span>
            <p className="text-sm font-black text-gray-800 dark:text-white">
              {t('dashboard.service_java_count', { count: data.java_count })}
            </p>
          </div>
        ) : (
          <div className="p-3 rounded-2xl bg-pastel-pink/15 dark:bg-dream-bg/60 border border-pastel-pink/35 dark:border-dream-border space-y-1">
            <div className="flex items-center gap-1.5 text-xs font-bold text-gray-500 dark:text-gray-400">
              <Cpu size={13} className="text-pink-500 dark:text-dream-neon-pink" />
              <span>{t('dashboard.host_cpu_mode')}</span>
            </div>
            <p className="text-sm font-black text-gray-800 dark:text-white truncate">
              {data?.cpu_quota_mode || '—'}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}

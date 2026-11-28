'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Port allocation and duplicate conflict overview widget ordered consistently with server management cards.
 * JA: サーバー並び順に連動し、各サーバーのメイン・サブ・RCON ポートと重複設定警告を表示するポートマップウィジェット。
 */

import Link from 'next/link'
import { AlertTriangle, Network } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardPortMapItem } from '@/types'

interface PortMapWidgetProps {
  ports?: DashboardPortMapItem[]
}

/**
 * EN: Render network port bindings and highlight shared port numbers across servers.
 * JA: 各サーバーの待受ポート番号と同一ポート重複設定の警告バッジを描画する。
 */
export default function PortMapWidget({ ports = [] }: PortMapWidgetProps) {
  const { t } = useI18n()

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Network size={18} className="text-blue-500 dark:text-dream-neon-blue" />
        <h2 className="font-black text-base text-gray-800 dark:text-white">
          {t('dashboard.widget_port_map')}
        </h2>
      </div>

      {ports.length === 0 ? (
        <p className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
          {t('dashboard.no_ports')}
        </p>
      ) : (
        <div className="space-y-2">
          {ports.map((item) => {
            const hasConflict = item.duplicate_ports.length > 0
            return (
              <Link
                key={item.server_id}
                href={`/servers/${item.server_id}/settings`}
                className="flex items-center justify-between gap-2 flex-wrap p-3 rounded-2xl bg-pastel-blue/10 dark:bg-dream-bg/60 border border-pastel-blue/25 dark:border-dream-border hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className={`status-dot ${item.status} shrink-0`} />
                  <span className="text-sm font-bold text-gray-800 dark:text-white truncate">
                    {item.display_name || item.name}
                  </span>
                </div>

                <div className="flex items-center gap-1.5 flex-wrap text-xs font-bold">
                  {item.port != null && (
                    <span className="px-2 py-0.5 rounded-lg bg-white dark:bg-dream-surface text-gray-700 dark:text-gray-200 border border-pastel-blue/30 dark:border-dream-border">
                      {t('dashboard.port_main')}: {item.port}
                    </span>
                  )}
                  {item.port_secondary != null && (
                    <span className="px-2 py-0.5 rounded-lg bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 border border-pastel-blue/30 dark:border-dream-border">
                      {t('dashboard.port_sub')}: {item.port_secondary}
                    </span>
                  )}
                  {item.rcon_enabled && item.rcon_port != null && (
                    <span className="px-2 py-0.5 rounded-lg bg-white dark:bg-dream-surface text-purple-700 dark:text-dream-neon-purple border border-pastel-purple/40 dark:border-dream-border">
                      {t('dashboard.port_rcon')}: {item.rcon_port}
                    </span>
                  )}
                  {hasConflict && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-dream-neon-yellow">
                      <AlertTriangle size={11} />
                      {t('dashboard.port_conflict', { ports: item.duplicate_ports.join(', ') })}
                    </span>
                  )}
                </div>
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}

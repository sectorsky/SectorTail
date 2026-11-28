'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Cross-server online players widget listing active players grouped by server with player page links.
 * JA: サーバー別に現在のオンラインプレイヤー一覧を表示し、プレイヤー管理画面へ遷移できるウィジェット。
 */

import Link from 'next/link'
import { ExternalLink, Users } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardOnlinePlayersData } from '@/types'

interface OnlinePlayersWidgetProps {
  data?: DashboardOnlinePlayersData
}

/**
 * EN: Render active players across permitted running servers.
 * JA: 権限のある稼働中サーバーで接続中のプレイヤー一覧を描画する。
 */
export default function OnlinePlayersWidget({ data }: OnlinePlayersWidgetProps) {
  const { t } = useI18n()
  const servers = data?.servers ?? []
  const total = data?.total_players ?? 0

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Users size={18} className="text-purple-500 dark:text-dream-neon-purple" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_online_players')}
          </h2>
        </div>
        <span className="px-2.5 py-0.5 rounded-full text-xs font-black bg-pastel-purple/30 dark:bg-purple-900/40 text-purple-800 dark:text-dream-neon-purple">
          {total} {t('dashboard.players_online')}
        </span>
      </div>

      {total === 0 || servers.every((s) => s.count === 0) ? (
        <div className="py-6 text-center text-xs font-semibold text-gray-400 dark:text-gray-400">
          {t('dashboard.no_online_players')}
        </div>
      ) : (
        <div className="space-y-3">
          {servers
            .filter((srv) => srv.count > 0)
            .map((srv) => (
              <div
                key={srv.server_id}
                className="p-3 rounded-2xl bg-pastel-purple/10 dark:bg-dream-bg/60 border border-pastel-purple/30 dark:border-dream-border space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-bold text-sm text-gray-800 dark:text-white truncate">
                      {srv.display_name || srv.name}
                    </span>
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 border border-pastel-purple/30 dark:border-dream-border">
                      {srv.source === 'live' ? t('dashboard.player_source_live') : t('dashboard.player_source_log')}
                    </span>
                  </div>
                  <Link
                    href={`/servers/${srv.server_id}/players`}
                    className="inline-flex items-center gap-1 text-xs font-bold text-purple-600 dark:text-dream-neon-purple hover:underline shrink-0"
                  >
                    <span>{t('dashboard.open_players')}</span>
                    <ExternalLink size={11} />
                  </Link>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {srv.players.map((name) => (
                    <span
                      key={name}
                      className="px-2.5 py-1 rounded-xl text-xs font-bold bg-white dark:bg-dream-surface text-gray-700 dark:text-gray-200 border border-pastel-blue/30 dark:border-dream-border shadow-xs"
                    >
                      {name}
                    </span>
                  ))}
                </div>
              </div>
            ))}
        </div>
      )}
    </div>
  )
}

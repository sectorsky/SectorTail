'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server status panel sorted by user server order with telemetry badges and inline power actions.
 * JA: サーバー並び順に連動し、稼働指標・警告バッジ・インライン起動/停止/再起動を提供するサーバー稼働状況ウィジェット。
 */

import { useState } from 'react'
import Link from 'next/link'
import { AlertTriangle, ExternalLink, Play, RotateCw, Server, Square, Terminal, Wrench } from 'lucide-react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import { formatMb, formatPercent, formatTps } from '@/lib/metricsFormat'
import { DashboardLiveServerItem, DashboardWidgetWidth } from '@/types'

interface LiveServersWidgetProps {
  servers?: DashboardLiveServerItem[]
  busyServerIds: Record<string, boolean>
  widgetWidth?: DashboardWidgetWidth
  onPowerAction: (serverId: string, action: 'start' | 'stop' | 'restart') => void
}

function statusBadgeClass(status: string): string {
  switch (status) {
    case 'running':
      return 'bg-green-100 text-green-700 dark:bg-green-900/35 dark:text-dream-neon-green'
    case 'starting':
      return 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/35 dark:text-dream-neon-yellow'
    case 'stopping':
      return 'bg-orange-100 text-orange-700 dark:bg-orange-900/35 dark:text-orange-300'
    case 'crashed':
      return 'bg-red-100 text-red-700 dark:bg-red-900/35 dark:text-red-300'
    case 'lost':
      return 'bg-purple-100 text-purple-700 dark:bg-purple-900/35 dark:text-dream-neon-purple'
    default:
      return 'bg-gray-100 text-gray-600 dark:bg-dream-bg dark:text-gray-300'
  }
}

/**
 * EN: Render live status table/list for permitted servers with safe inline lifecycle buttons.
 * JA: 許可済みサーバーのライブ状態一覧と権限制御付きインライン電源操作を描画する。
 */
export default function LiveServersWidget({
  servers = [],
  busyServerIds,
  widgetWidth = 'full',
  onPowerAction,
}: LiveServersWidgetProps) {
  const { t } = useI18n()
  const [confirmPower, setConfirmPower] = useState<{ srv: DashboardLiveServerItem; action: 'stop' | 'restart' } | null>(null)
  const isFullWidth = widgetWidth === 'full'

  const triggerPower = (srv: DashboardLiveServerItem, action: 'start' | 'stop' | 'restart') => {
    if (action !== 'start' && (srv.player_count ?? 0) >= 1) {
      setConfirmPower({ srv, action })
      return
    }
    onPowerAction(srv.id, action)
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <Server size={18} className="text-blue-500 dark:text-dream-neon-blue" />
          <h2 className="font-black text-base text-gray-800 dark:text-white">
            {t('dashboard.widget_live_servers')}
          </h2>
        </div>
        <Link
          href="/servers"
          className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 dark:text-dream-neon-blue hover:underline"
        >
          <span>{t('dashboard.manage_servers')}</span>
          <ExternalLink size={12} />
        </Link>
      </div>

      {servers.length === 0 ? (
        <div className="text-center py-8 text-gray-400 dark:text-gray-400">
          <Server size={40} className="mx-auto mb-2 opacity-30" />
          <p className="text-sm font-bold">{t('dashboard.no_servers')}</p>
          <p className="text-xs mt-1">{t('dashboard.no_servers_hint')}</p>
        </div>
      ) : (
        <div className={isFullWidth ? 'grid grid-cols-1 gap-3 xl:grid-cols-2' : 'space-y-2.5'}>
          {servers.map((srv) => {
            const busy = Boolean(busyServerIds[srv.id])
            const isRunning = srv.status === 'running'
            const isStopped = srv.status === 'stopped' || srv.status === 'crashed'
            const statusText = t(`server.status.${srv.status}`) || srv.status
            const playerText =
              srv.player_count != null
                ? `${srv.player_count}${srv.player_max != null ? `/${srv.player_max}` : ''}`
                : '—'
            const tpsText = srv.tps != null ? formatTps(srv.tps) : '—'
            const tpsDisplay = `${tpsText}${srv.mspt != null ? ` / ${srv.mspt.toFixed(1)}ms` : ''}`
            const metrics = [
              { key: 'players', label: t('dashboard.col_players'), value: playerText },
              { key: 'tps', label: t('dashboard.col_tps_mspt'), value: tpsDisplay },
              { key: 'cpu', label: t('dashboard.cpu'), value: formatPercent(srv.cpu_percent) || '—' },
              { key: 'memory', label: t('dashboard.memory'), value: formatMb(srv.memory_mb) || '—' },
            ]

            return (
              <div
                key={srv.id}
                className="flex h-full flex-col justify-between gap-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-3.5 shadow-xs transition-shadow hover:shadow-sm dark:border-dream-border dark:bg-dream-bg/60"
              >
                <div className="flex items-start gap-2.5 min-w-0">
                  <span className={`status-dot ${srv.status} mt-1.5 shrink-0`} />
                  <div className="min-w-0 flex-1 space-y-2.5">
                    <div className="flex items-center gap-x-2 gap-y-1 flex-wrap">
                      <Link
                        href={`/servers/${srv.id}`}
                        className="font-extrabold text-sm text-gray-800 dark:text-white hover:text-blue-600 dark:hover:text-dream-neon-blue break-words min-w-0"
                      >
                        {srv.display_name || srv.name}
                      </Link>
                      <span className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                        {srv.server_type} · :{srv.port}
                      </span>
                      <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${statusBadgeClass(srv.status)}`}>
                        {statusText}
                      </span>
                      {srv.maintenance_mode && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-700 dark:bg-amber-900/35 dark:text-dream-neon-yellow">
                          <Wrench size={10} /> {t('dashboard.maintenance_badge')}
                        </span>
                      )}
                      {srv.threshold_alerts.length > 0 && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-700 dark:bg-red-900/35 dark:text-red-300">
                          <AlertTriangle size={10} /> {t('dashboard.threshold_warn')} ({srv.threshold_alerts.join('/')})
                        </span>
                      )}
                    </div>

                    <div className={isFullWidth ? 'grid grid-cols-2 gap-2 sm:grid-cols-4' : 'grid grid-cols-2 gap-2'}>
                      {metrics.map((metric) => (
                        <div
                          key={metric.key}
                          className="flex flex-col px-2.5 py-1.5 rounded-xl bg-white/75 dark:bg-dream-surface/70 border border-pastel-blue/25 dark:border-dream-border/60 shadow-xs min-w-0"
                        >
                          <span className="text-[10px] font-bold text-gray-500 dark:text-gray-400 leading-tight truncate">
                            {metric.label}
                          </span>
                          <strong className="text-xs font-extrabold text-gray-700 dark:text-gray-200 truncate">
                            {metric.value}
                          </strong>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="mt-auto flex items-center justify-between gap-2 flex-wrap pt-2.5 border-t border-pastel-blue/25 dark:border-dream-border/60">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {isStopped && !srv.ghost && srv.can_start && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => triggerPower(srv, 'start')}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-green/60 dark:bg-emerald-900/50 text-emerald-800 dark:text-dream-neon-green text-xs font-bold hover:opacity-90 shadow-xs transition-opacity whitespace-nowrap disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        <Play size={12} /> {t('dashboard.btn_start')}
                      </button>
                    )}
                    {isRunning && !srv.ghost && srv.can_restart && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => triggerPower(srv, 'restart')}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-blue/50 dark:bg-blue-900/40 text-blue-800 dark:text-dream-neon-blue text-xs font-bold hover:opacity-90 shadow-xs transition-opacity whitespace-nowrap disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        <RotateCw size={12} /> {t('dashboard.btn_restart')}
                      </button>
                    )}
                    {isRunning && !srv.ghost && srv.can_stop && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => triggerPower(srv, 'stop')}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-pastel-pink/60 dark:bg-pink-900/40 text-pink-800 dark:text-dream-neon-pink text-xs font-bold hover:opacity-90 shadow-xs transition-opacity whitespace-nowrap disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        <Square size={12} /> {t('dashboard.btn_stop')}
                      </button>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 flex-wrap ml-auto">
                    {srv.can_console && !srv.ghost && (
                      <Link
                        href={`/servers/${srv.id}/console`}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/40 dark:border-dream-border text-gray-700 dark:text-gray-200 text-xs font-bold hover:bg-pastel-blue/15 shadow-xs whitespace-nowrap"
                      >
                        <Terminal size={12} /> {t('dashboard.open_console')}
                      </Link>
                    )}
                    <Link
                      href={`/servers/${srv.id}`}
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 text-xs font-bold hover:bg-pastel-blue/15 shadow-xs whitespace-nowrap"
                    >
                      {t('dashboard.open_detail')}
                    </Link>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(confirmPower)}
        tone="warning"
        title={confirmPower?.action === 'restart' ? t('server.action.restart') : t('server.action.stop')}
        description={
          confirmPower
            ? t('server_detail.players_online_power_confirm', {
                name: confirmPower.srv.display_name || confirmPower.srv.name,
                count: confirmPower.srv.player_count ?? 1,
                action: confirmPower.action === 'restart' ? t('server.action.restart') : t('server.action.stop'),
              })
            : ''
        }
        confirmLabel={confirmPower?.action === 'restart' ? t('server.action.restart') : t('server.action.stop')}
        loading={Boolean(confirmPower && busyServerIds[confirmPower.srv.id])}
        onCancel={() => setConfirmPower(null)}
        onConfirm={() => {
          if (!confirmPower) return
          onPowerAction(confirmPower.srv.id, confirmPower.action)
          setConfirmPower(null)
        }}
      />
    </div>
  )
}

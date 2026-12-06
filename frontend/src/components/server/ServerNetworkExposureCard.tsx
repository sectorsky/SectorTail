'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server network exposure card displaying UPnP/NAT-PMP toggle, active port mappings, and linked tunnels.
 * JA: サーバー単位の自動 UPnP/NAT-PMP ポート開放トグル、開放状態一覧、および外部トンネル要約カード。
 */

import React, { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { Globe, RefreshCw, ArrowUpRight } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { networkApi, type ServerNetworkStatus } from '@/lib/api/network'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

interface ServerNetworkExposureCardProps {
  serverId: string
  server: MinecraftServer
  canWriteSettings: boolean
}

export default function ServerNetworkExposureCard({
  serverId,
  server,
  canWriteSettings,
}: ServerNetworkExposureCardProps) {
  const { t } = useI18n()
  const { user } = useAuth()
  const [statusData, setStatusData] = useState<ServerNetworkStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)

  const loadStatus = useCallback(async () => {
    setLoading(true)
    try {
      const res = await networkApi.getServerNetworkStatus(serverId)
      setStatusData(res.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => {
    void loadStatus()
  }, [loadStatus])

  const handleToggleUpnp = async (enabled: boolean) => {
    setSyncing(true)
    try {
      await serverApi.update(serverId, { upnp_enabled: enabled })
      const res = await networkApi.syncServerNetworkPorts(serverId)
      setStatusData(res.data)
      toast.success(t('server_detail.network.synced_msg'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSyncing(false)
    }
  }

  const handleSyncNow = async () => {
    setSyncing(true)
    try {
      const res = await networkApi.syncServerNetworkPorts(serverId)
      setStatusData(res.data)
      toast.success(t('server_detail.network.synced_msg'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSyncing(false)
    }
  }

  const upnpEnabled = statusData ? statusData.upnp_enabled : Boolean(server.upnp_enabled)

  return (
    <div className="card-puffy space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="rounded-xl bg-pastel-blue/25 p-2 text-blue-600 dark:bg-dream-surface dark:text-dream-neon-blue">
            <Globe size={18} />
          </div>
          <div>
            <h3 className="text-base font-black text-gray-800 dark:text-white">
              {t('server_detail.network.title')}
            </h3>
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
              {t('server_detail.network.subtitle')}
            </p>
          </div>
        </div>

        {user?.role === 'admin' && (
          <Link
            href="/admin/network"
            className="btn-puffy inline-flex items-center gap-1 px-3 py-1.5 text-xs font-bold text-gray-800 dark:text-gray-900"
          >
            <span>{t('server_detail.network.manage_admin')}</span>
            <ArrowUpRight size={13} />
          </Link>
        )}
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-4" />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3.5 dark:border-dream-border dark:bg-dream-bg">
            <label className="inline-flex cursor-pointer items-center gap-2.5 text-xs font-bold text-gray-800 dark:text-gray-200">
              <input
                type="checkbox"
                disabled={!canWriteSettings || syncing}
                checked={upnpEnabled}
                onChange={(e) => void handleToggleUpnp(e.target.checked)}
                className="rounded border-pastel-blue/50 disabled:opacity-50"
              />
              <span>{t('server_detail.network.upnp_toggle')}</span>
            </label>

            {canWriteSettings && (
              <button
                type="button"
                disabled={syncing}
                onClick={() => void handleSyncNow()}
                className="btn-puffy flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-50 dark:text-gray-900"
              >
                <RefreshCw size={13} className={syncing ? 'animate-spin' : ''} />
                <span>{t('server_detail.network.sync_btn')}</span>
              </button>
            )}
          </div>

          {statusData && statusData.mappings.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-black text-gray-700 dark:text-gray-300">
                {t('server_detail.network.mappings_title')}
              </div>
              <div className="space-y-1.5">
                {statusData.mappings.map((m) => (
                  <div
                    key={m.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-pastel-blue/20 bg-white/75 px-3 py-2 text-xs font-bold dark:border-dream-border dark:bg-dream-bg"
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-gray-800 dark:text-white">
                        {m.protocol} {m.internal_port} → {m.external_ip ? `${m.external_ip}:` : ''}
                        {m.external_port}
                      </span>
                      <span className="text-[11px] uppercase text-gray-400">
                        ({m.mechanism})
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                        m.status === 'active'
                          ? 'bg-pastel-green/40 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                          : m.status === 'failed'
                            ? 'bg-pastel-pink/40 text-rose-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                            : 'bg-pastel-blue/20 text-gray-600 dark:bg-dream-surface dark:text-gray-300'
                      }`}
                    >
                      {t(`server_detail.network.status_${m.status}`)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {statusData && statusData.tunnels.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-black text-gray-700 dark:text-gray-300">
                {t('server_detail.network.linked_tunnels')}
              </div>
              <div className="space-y-1.5">
                {statusData.tunnels.map((tun) => (
                  <div
                    key={tun.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-pastel-blue/20 bg-white/75 px-3 py-2 text-xs font-bold dark:border-dream-border dark:bg-dream-bg"
                  >
                    <span>
                      {tun.name} ({tun.provider})
                    </span>
                    <span className="font-mono text-emerald-700 dark:text-dream-neon-green">
                      {tun.public_address || t(`network.tunnels.status_${tun.status}`)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

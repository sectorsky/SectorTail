'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Per-server network exposure card displaying UPnP/NAT-PMP toggle, active port mappings, and linked tunnels.
 * JA: サーバー単位の自動 UPnP/NAT-PMP ポート開放トグル、開放状態一覧、および外部トンネル要約カード。
 */

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { Globe, RefreshCw, ArrowUpRight } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import PrivateAddress from '@/components/ui/PrivateAddress'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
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

  const rows = [
    ...(statusData?.mappings ?? []).map((mapping) => ({
      key: `map-${mapping.id}`,
      title: `${mapping.protocol} ${mapping.internal_port} → ${mapping.external_ip ? `${mapping.external_ip}:` : ''}${mapping.external_port}`,
      detail: mapping.mechanism,
      state: t(`server_detail.network.status_${mapping.status}`),
    })),
    ...(statusData?.tunnels ?? []).map((tunnel) => ({
      key: `tunnel-${tunnel.id}`,
      title: tunnel.public_address || tunnel.name,
      detail: `${tunnel.name} (${tunnel.provider})`,
      state: t(`network.tunnels.status_${tunnel.status}`),
    })),
  ]

  return (
    <SectionCard
      title={t('server_detail.network.title')}
      icon={Globe}
      description={t('server_detail.network.subtitle')}
      actions={user?.role === 'admin' && (
        <Link href="/admin/network" className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">{t('server_detail.network.manage_admin')} <ArrowUpRight size={16} aria-hidden="true" /></Link>
      )}
    >
      {loading ? <LoadingSpinner size="sm" className="py-4" /> : (
        <div className="space-y-4">
          <Switch checked={upnpEnabled} onChange={(enabled) => void handleToggleUpnp(enabled)} disabled={!canWriteSettings || syncing} label={t('server_detail.network.upnp_toggle')} description={t('server_detail.network.upnp_hint')} />
          {rows.length > 0 && (
            <ul className="space-y-2">
              {rows.map((row) => (
                <li key={row.key} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-2xl surface-inset px-4 py-3">
                  <span className="min-w-0 flex-1 basis-56">
                    <span className="block break-all tabular-nums text-sm font-bold text-gray-800 dark:text-white"><PrivateAddress text={row.title} /></span>
                    <span className="block text-sm text-gray-600 dark:text-gray-300">{row.detail}</span>
                  </span>
                  <span className="text-sm font-bold text-gray-700 dark:text-gray-200">{row.state}</span>
                </li>
              ))}
            </ul>
          )}
          {canWriteSettings && (
            <button type="button" disabled={syncing} onClick={() => void handleSyncNow()} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
              <RefreshCw size={16} aria-hidden="true" className={syncing ? 'animate-spin' : undefined} /> {t('server_detail.network.sync_btn')}
            </button>
          )}
        </div>
      )}
    </SectionCard>
  )
}

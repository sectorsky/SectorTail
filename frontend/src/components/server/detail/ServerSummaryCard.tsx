'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Overview card with the server's edition, connection address, MOTD, and current figures.
 * JA: サーバーの種別・接続先・MOTD・現在の数値を表示する概要カード。
 */
import { useEffect, useState } from 'react'
import { Check, Copy, MessageSquare } from 'lucide-react'
import toast from 'react-hot-toast'
import MotdPreview from '@/components/server/MotdPreview'
import { RevealButton } from '@/components/ui/PrivateAddress'
import ServerDetailOverviewGrid from '@/components/server/detail/ServerDetailOverviewGrid'
import { useRevealedAddress } from '@/hooks/useRevealedAddress'
import { copyTextSafe, decodeStoredMotd, getConnectionAddress } from '@/lib/serverDetailFormat'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import { cn, SERVER_TYPE_COLORS } from '@/lib/utils'
import type { MinecraftServer, ServerStatusInfo } from '@/types'

interface ServerSummaryCardProps {
  server: MinecraftServer
  liveStatus: ServerStatusInfo | null
  nowTick: number
  timezone: string
  locale: string
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Edition, version, connection address, MOTD, and current figures of one server.
 * JA: 種別・バージョン・接続先・MOTD・現在の数値をまとめたカード。
 */
export default function ServerSummaryCard({ server, liveStatus, nowTick, timezone, locale, t }: ServerSummaryCardProps) {
  const [hostname, setHostname] = useState('')
  const [copiedAddr, setCopiedAddr] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (typeof window !== 'undefined') setHostname(window.location.hostname)
    }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  const isBedrock = server.server_type === 'bedrock'
  const isProxy = isProxyServerType(server.server_type)

  const connectAddress = getConnectionAddress(server.port, hostname, isBedrock)
  const address = useRevealedAddress(connectAddress)
  const handleCopyAddress = async () => {
    if (!connectAddress) return
    const ok = await copyTextSafe(connectAddress)
    if (ok) {
      setCopiedAddr(true)
      toast.success(address.isPrivate ? t('ui.copied') : t('server_detail.address_copied', { address: connectAddress }))
      window.setTimeout(() => setCopiedAddr(false), 1800)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <div className="card-puffy p-4 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full px-2 py-0.5 text-xs font-bold surface-inset text-gray-600 dark:text-gray-300">
          {t(`server.category.${server.category || getCategoryByServerType(server.server_type)}`)}
        </span>
        <span className={cn('rounded-full px-2 py-0.5 text-xs font-bold', SERVER_TYPE_COLORS[server.server_type])}>
          {t(`server.type.${server.server_type}`) || server.server_type}
        </span>
        <span className="text-xs text-gray-400">
          {isBedrock ? (server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.bedrock_latest')) : server.mc_version}
        </span>
        {connectAddress && (
          <>
          <button
            type="button"
            onClick={() => void handleCopyAddress()}
            title={t('server_detail.copy_address_hint')}
            className="inline-flex items-center gap-1 rounded-full border border-line bg-white/80 dark:bg-dream-surface px-2.5 py-0.5 tabular-nums text-xs font-bold text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 transition-colors"
          >
            <span>{address.shown}</span>
            {copiedAddr ? <Check size={11} className="text-emerald-500" /> : <Copy size={11} className="text-gray-400" />}
          </button>
          {address.isPrivate && <RevealButton hidden={address.hidden} onClick={address.toggle} />}
          </>
        )}
      </div>

      {!isProxy && (
        <div className="mt-3 max-w-2xl sm:mt-4">
          <div className="mb-1.5 flex items-center gap-1.5">
            <MessageSquare size={12} className="text-gray-400 dark:text-gray-500" />
            <span className="text-xs font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400">
              {isBedrock ? t('server_detail.motd_title_bedrock') : t('server_detail.motd_title_java')}
            </span>
          </div>
          <MotdPreview
            text={decodeStoredMotd(server.motd || '', isBedrock)}
            placeholder={t('server_detail.motd_empty')}
          />
        </div>
      )}

      <ServerDetailOverviewGrid
        server={server}
        liveStatus={liveStatus}
        nowTick={nowTick}
        timezone={timezone}
        locale={locale}
        t={t}
      />
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Leads from "I want to play with a friend" to the address that friend should type in.
 * JA: 「友達と遊びたい」から、その友達が入力する接続先までを案内するカード。
 */
import { useState } from 'react'
import Link from 'next/link'
import { House, Router, Send, Share2, Waypoints } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import CopyAddress from '@/components/ui/CopyAddress'
import SectionCard from '@/components/ui/SectionCard'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { useInvite, type InviteAddress } from '@/hooks/useInvite'
import { getConnectionAddress } from '@/lib/serverDetailFormat'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

type Place = 'near' | 'far'
const PANEL = 'space-y-2.5 rounded-3xl border-2 border-pastel-blue/50 bg-white p-4 dark:border-dream-border dark:bg-dream-surface/60'

/**
 * EN: Bedrock clients ask for the address and port in separate boxes, so they are shown separately.
 * JA: 統合版ではアドレスとポートを別々の欄に入力するため、分けて表示する。
 */
function Address({ host, port, bedrock }: { host: string; port: number | null; bedrock: boolean }) {
  const { t } = useI18n()
  if (!bedrock || port === null) {
    return <CopyAddress label={t('invite.address')} address={port === null ? host : getConnectionAddress(port, host, bedrock)} />
  }
  return (
    <div className="space-y-2.5">
      <CopyAddress label={t('invite.address')} address={host} />
      <CopyAddress label={t('invite.port')} address={String(port)} />
    </div>
  )
}

export default function InviteFriendsCard({ server }: { server: MinecraftServer }) {
  const { t } = useI18n()
  const invite = useInvite(server)
  const [place, setPlace] = useState<Place>('near')
  const [confirming, setConfirming] = useState(false)
  const [opening, setOpening] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const bedrock = ['bedrock', 'geyser_standalone', 'bedrock_connect', 'waterdogpe'].includes(server.server_type)
  const unreachable = Boolean(invite.diagnostics?.cgnat_suspected)

  const choosePlace = (next: Place) => {
    setPlace(next)
    if (next === 'far' && !invite.diagnostics && !invite.diagnosing) void invite.diagnose()
  }

  const openPort = async () => {
    setConfirming(false)
    setOpening(true)
    setProblem(null)
    try {
      const reason = await invite.openPort()
      if (reason === null) toast.success(t('invite.port_opened'))
      else setProblem(reason ? `${t('invite.port_failed')} (${reason})` : t('invite.port_failed'))
    } catch (err) {
      setProblem(extractErrorMessage(err, t('invite.port_failed'), t))
    } finally {
      setOpening(false)
    }
  }

  const near = invite.sameNetworkHost ? (
    <Address host={invite.sameNetworkHost} port={server.port} bedrock={bedrock} />
  ) : invite.diagnosing ? (
    <LoadingSpinner size="sm" className="py-3" />
  ) : (
    <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
      {t(invite.diagnostics?.is_container ? 'invite.unknown_container' : 'invite.unknown_address', { port: server.port })}
    </p>
  )

  const ready = (item: InviteAddress) => (
    <div key={item.key} className="space-y-1.5">
      <Address host={item.host} port={item.port} bedrock={bedrock} />
      <p className="text-sm text-gray-600 dark:text-gray-300">{t(`invite.via_${item.kind}`)}</p>
    </div>
  )

  const routerOption = (
    <div key="router" className={PANEL}>
      <h3 className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
        <Router size={18} aria-hidden="true" /> {t('invite.router_title')}
      </h3>
      <p className="text-sm text-gray-600 dark:text-gray-300">{t(unreachable ? 'invite.router_unreachable' : 'invite.router_desc')}</p>
      {!unreachable && (
        <button type="button" disabled={opening} onClick={() => setConfirming(true)} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-60">
          {opening ? t('invite.router_working') : t('invite.router_action')}
        </button>
      )}
      {problem && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{problem}</p>}
    </div>
  )
  const tunnelOption = (
    <div key="tunnel" className={PANEL}>
      <h3 className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
        <Waypoints size={18} aria-hidden="true" /> {t('invite.tunnel_title')}
      </h3>
      <p className="text-sm text-gray-600 dark:text-gray-300">{t('invite.tunnel_desc')}</p>
      <Link href="/admin/network" className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('invite.tunnel_action')}</Link>
    </div>
  )

  const far = invite.remote.length > 0 ? (
    <div className="space-y-3">{invite.remote.map(ready)}</div>
  ) : !invite.isAdmin ? (
    <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.ask_admin')}</p>
  ) : invite.diagnosing ? (
    <LoadingSpinner size="sm" className="py-3" />
  ) : (
    <div className="space-y-3">
      <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.far_intro')}</p>
      {unreachable || !invite.canOpenPort ? [tunnelOption, invite.canOpenPort && routerOption] : [routerOption, tunnelOption]}
    </div>
  )

  return (
    <SectionCard title={t('invite.title')} icon={Share2}>
      <SegmentedTabs<Place>
        label={t('invite.where')}
        value={place}
        onChange={choosePlace}
        options={[
          { key: 'near', label: t('invite.near'), icon: House },
          { key: 'far', label: t('invite.far'), icon: Send },
        ]}
        className="w-full"
      />
      {(place === 'near' ? Boolean(invite.sameNetworkHost) : invite.remote.length > 0) && <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.desc')}</p>}
      {place === 'near' ? near : far}
      <p className="text-sm text-gray-600 dark:text-gray-300">
        {server.status === 'running' ? t(bedrock ? 'invite.how_bedrock' : 'invite.how_java') : t('invite.start_first')}
      </p>
      <ConfirmActionModal
        open={confirming}
        tone="warning"
        title={t('invite.router_title')}
        description={t('invite.router_confirm')}
        confirmLabel={t('invite.router_action')}
        onCancel={() => setConfirming(false)}
        onConfirm={() => void openPort()}
      />
    </SectionCard>
  )
}

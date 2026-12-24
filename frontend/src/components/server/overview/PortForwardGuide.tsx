'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What to enter on the router's own page to forward the port by hand, and the address to share afterwards.
 * JA: 自分でポート開放するときに、ルーターの設定画面へ入力する内容と、そのあと友達に伝える接続先。
 */
import { RefreshCw } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import InviteAddressRow from '@/components/server/overview/InviteAddressRow'
import CopyField from '@/components/ui/CopyField'
import { useI18n } from '@/contexts/I18nContext'
import type { useInvite } from '@/hooks/useInvite'
import type { MinecraftServer } from '@/types'

interface PortForwardGuideProps {
  server: MinecraftServer
  bedrock: boolean
  invite: ReturnType<typeof useInvite>
}

const STEP = 'text-sm font-extrabold text-gray-800 dark:text-white'
const NOTE = 'text-sm text-gray-600 dark:text-gray-300'

export default function PortForwardGuide({ server, bedrock, invite }: PortForwardGuideProps) {
  const { t } = useI18n()
  const { lanIp, externalHost, routerAddress, publicAddress, findingAddress, findAddress, unreachable } = invite
  const found = publicAddress?.status === 'found' ? publicAddress : null
  // EN: Behind a second router or a VPN, the outside sees another address than the one the router reports.
  // JA: ルーターが 2 台ある場合や VPN を使っている場合は、外から見えるアドレスがルーターの値と異なる。
  const mismatch = Boolean(found && routerAddress && found.address !== routerAddress)
  const recheck = (label: string) => (
    <button type="button" disabled={findingAddress} onClick={() => void findAddress(true)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-60">
      <RefreshCw size={16} aria-hidden="true" className={findingAddress ? 'animate-spin' : undefined} /> {label}
    </button>
  )

  return (
    <div className="space-y-4 border-t-2 border-pastel-blue/40 pt-4 dark:border-dream-border">
      <div className="space-y-2.5">
        <h4 className={STEP}>{t('invite.guide_router')}</h4>
        <p className={NOTE}>{t('invite.guide_router_hint')}</p>
        {lanIp ? (
          <CopyField label={t('invite.guide_lan_ip')} value={lanIp} />
        ) : (
          <p className={NOTE}>{t('invite.guide_lan_ip_unknown')}</p>
        )}
        <CopyField label={t(bedrock ? 'invite.guide_port_udp' : 'invite.guide_port_tcp')} value={String(server.port)} />
      </div>
      <div className="space-y-2.5">
        <h4 className={STEP}>{t('invite.guide_share')}</h4>
        {unreachable ? (
          <p className={NOTE}>{t('invite.guide_unreachable')}</p>
        ) : externalHost ? (
          <>
            <InviteAddressRow host={externalHost} port={server.port} bedrock={bedrock} />
            {mismatch && <p role="alert" className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">{t('invite.ip_mismatch')}</p>}
            <p className={NOTE}>{t('invite.ip_private')}</p>
            <p className={NOTE}>
              {routerAddress ? t(found && !mismatch ? 'invite.ip_confirmed' : 'invite.ip_from_router') : t('invite.ip_from_service', { service: found?.provider ?? '' })}
              {' '}{t('invite.ip_not_a_check')}
            </p>
            {(!routerAddress || !found) && recheck(t(routerAddress ? 'invite.ip_check_outside' : 'invite.ip_recheck'))}
          </>
        ) : findingAddress || invite.diagnosing ? (
          <LoadingSpinner size="sm" message={t('invite.ip_finding')} className="py-3" />
        ) : (
          <>
            <p className={NOTE}>{t(publicAddress?.status === 'disabled' ? 'invite.ip_disabled' : 'invite.guide_external_unknown', { port: server.port })}</p>
            {publicAddress?.status === 'failed' && recheck(t('invite.ip_recheck'))}
          </>
        )}
      </div>
      <p className={NOTE}>{t('invite.guide_trouble')}</p>
    </div>
  )
}

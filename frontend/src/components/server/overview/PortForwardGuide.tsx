'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: What to enter on the router's own page to forward the port by hand, and the address to share afterwards.
 * JA: 自分でポート開放するときに、ルーターの設定画面へ入力する内容と、そのあと友達に伝える接続先。
 */
import InviteAddressRow from '@/components/server/overview/InviteAddressRow'
import CopyField from '@/components/ui/CopyField'
import { useI18n } from '@/contexts/I18nContext'
import type { MinecraftServer } from '@/types'

interface PortForwardGuideProps {
  server: MinecraftServer
  bedrock: boolean
  lanIp: string
  /** EN: Address of the home as seen from the internet, or empty. JA: インターネットから見た家のアドレス。不明なら空。 */
  externalHost: string
}

const STEP = 'text-sm font-extrabold text-gray-800 dark:text-white'
const NOTE = 'text-sm text-gray-600 dark:text-gray-300'

export default function PortForwardGuide({ server, bedrock, lanIp, externalHost }: PortForwardGuideProps) {
  const { t } = useI18n()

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
        {externalHost ? (
          <InviteAddressRow host={externalHost} port={server.port} bedrock={bedrock} />
        ) : (
          <p className={NOTE}>{t('invite.guide_external_unknown', { port: server.port })}</p>
        )}
      </div>
      <p className={NOTE}>{t('invite.guide_trouble')}</p>
    </div>
  )
}

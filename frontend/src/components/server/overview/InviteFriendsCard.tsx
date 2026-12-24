'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Leads from "I want to play with a friend" to the address that friend should type in.
 * JA: 「友達と遊びたい」から、その友達が入力する接続先までを案内するカード。
 */
import { useState } from 'react'
import { House, Send, Share2 } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import InviteAddressRow from '@/components/server/overview/InviteAddressRow'
import InviteRemoteSetup from '@/components/server/overview/InviteRemoteSetup'
import SectionCard from '@/components/ui/SectionCard'
import SegmentedTabs from '@/components/ui/SegmentedTabs'
import { useI18n } from '@/contexts/I18nContext'
import { useInvite } from '@/hooks/useInvite'
import { usesBedrockProtocol } from '@/lib/serverTypes'
import type { MinecraftServer } from '@/types'

type Place = 'near' | 'far'

export default function InviteFriendsCard({ server }: { server: MinecraftServer }) {
  const { t } = useI18n()
  const invite = useInvite(server)
  const [place, setPlace] = useState<Place>('near')
  const bedrock = usesBedrockProtocol(server.server_type)
  const hasAddress = place === 'near' ? Boolean(invite.sameNetworkHost) : invite.remote.length > 0

  const choosePlace = (next: Place) => {
    setPlace(next)
    if (next === 'far' && !invite.diagnostics && !invite.diagnosing) void invite.diagnose()
  }

  const near = invite.sameNetworkHost ? (
    <InviteAddressRow host={invite.sameNetworkHost} port={server.port} bedrock={bedrock} />
  ) : invite.diagnosing ? (
    <LoadingSpinner size="sm" className="py-3" />
  ) : (
    <p className="rounded-2xl bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800 dark:bg-amber-900/20 dark:text-amber-200">
      {t(invite.diagnostics?.is_container ? 'invite.unknown_container' : 'invite.unknown_address', { port: server.port })}
    </p>
  )

  const far = invite.remote.length > 0 ? (
    <div className="space-y-3">
      {invite.remote.map((item) => (
        <div key={item.key} className="space-y-1.5">
          <InviteAddressRow host={item.host} port={item.port} bedrock={bedrock} />
          <p className="text-sm text-gray-600 dark:text-gray-300">{t(`invite.via_${item.kind}`)}</p>
        </div>
      ))}
    </div>
  ) : !invite.isAdmin ? (
    <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.ask_admin')}</p>
  ) : invite.diagnosing ? (
    <LoadingSpinner size="sm" className="py-3" />
  ) : (
    <InviteRemoteSetup server={server} bedrock={bedrock} invite={invite} />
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
      {hasAddress && <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.desc')}</p>}
      {place === 'near' ? near : far}
      <p className="text-sm text-gray-600 dark:text-gray-300">
        {server.status === 'running' ? t(bedrock ? 'invite.how_bedrock' : 'invite.how_java') : t('invite.start_first')}
      </p>
    </SectionCard>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Ways to let a friend join from another place: forwarding the port, automatically or by hand, and a tunnel.
 * JA: 離れた場所の友達が参加できるようにする方法。ポート開放（自動または自分で設定）と、トンネルを案内する。
 */
import { useEffect, useId, useState } from 'react'
import Link from 'next/link'
import { ChevronDown, Router, Waypoints } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import PortForwardGuide from '@/components/server/overview/PortForwardGuide'
import { useI18n } from '@/contexts/I18nContext'
import type { useInvite } from '@/hooks/useInvite'
import { cn, extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

const PANEL = 'space-y-3 rounded-3xl border-2 border-line bg-white p-4 dark:bg-dream-surface'
const TITLE = 'flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white'
const TEXT = 'text-sm text-gray-600 dark:text-gray-300'

interface InviteRemoteSetupProps {
  server: MinecraftServer
  bedrock: boolean
  invite: ReturnType<typeof useInvite>
}

export default function InviteRemoteSetup({ server, bedrock, invite }: InviteRemoteSetupProps) {
  const { t } = useI18n()
  const guideId = useId()
  const [guideOpen, setGuideOpen] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [opening, setOpening] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const { unreachable, canOpenPort, routerAddress, publicAddress, findAddress } = invite
  // EN: Opening the guide is what asks an outside service, and only when the router could not tell the address.
  // JA: 外部サービスへ問い合わせるのは案内を開いたときだけとし、ルーターから分かった場合は問い合わせない。
  const shouldFind = guideOpen && !unreachable && !routerAddress && !publicAddress && !invite.diagnosing
  useEffect(() => { if (shouldFind) void findAddress() }, [shouldFind, findAddress])
  const canAutomate = canOpenPort && !unreachable

  const openPort = async () => {
    setConfirming(false)
    setOpening(true)
    setProblem(null)
    try {
      const reason = await invite.openPort()
      if (reason === null) {
        toast.success(t('invite.port_opened'))
        return
      }
      setProblem(reason ? `${t('invite.port_failed')} (${reason})` : t('invite.port_failed'))
      setGuideOpen(true)
    } catch (err) {
      setProblem(extractErrorMessage(err, t('invite.port_failed'), t))
    } finally {
      setOpening(false)
    }
  }

  const forwarding = (
    <section key="forwarding" className={PANEL}>
      <h3 className={TITLE}><Router size={18} aria-hidden="true" /> {t('invite.forward_title')}</h3>
      <p className={TEXT}>{t(unreachable ? 'invite.forward_unreachable' : 'invite.forward_desc')}</p>
      <div className="flex flex-wrap gap-2.5">
        {canAutomate && (
          <button type="button" disabled={opening} onClick={() => setConfirming(true)} className="btn-puffy min-h-11 px-4 text-sm disabled:opacity-60">
            {opening ? t('invite.router_working') : t('invite.router_action')}
          </button>
        )}
        <button type="button" aria-expanded={guideOpen} aria-controls={guideId} onClick={() => setGuideOpen((open) => !open)} className="btn-plain inline-flex min-h-11 items-center gap-1.5 px-4 text-sm">
          {t('invite.forward_manual')}
          <ChevronDown size={16} aria-hidden="true" className={cn('transition-transform', guideOpen && 'rotate-180')} />
        </button>
      </div>
      {problem && <p role="alert" className="text-sm font-bold text-red-600 dark:text-red-300">{problem}</p>}
      <div id={guideId} hidden={!guideOpen}>
        <PortForwardGuide server={server} bedrock={bedrock} invite={invite} />
      </div>
      {!guideOpen && !unreachable && <p className={TEXT}>{t('invite.forward_done')}</p>}
    </section>
  )

  const tunnel = (
    <section key="tunnel" className={PANEL}>
      <h3 className={TITLE}><Waypoints size={18} aria-hidden="true" /> {t('invite.tunnel_title')}</h3>
      <p className={TEXT}>{t('invite.tunnel_desc')}</p>
      <Link href={`/admin/network?server=${server.id}`} className={cn(unreachable ? 'btn-puffy' : 'btn-plain', 'inline-flex min-h-11 items-center px-4 text-sm')}>{t('invite.tunnel_action')}</Link>
    </section>
  )

  return (
    <div className="space-y-3">
      <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('invite.far_intro')}</p>
      {unreachable ? [tunnel, forwarding] : [forwarding, tunnel]}
      <ConfirmActionModal
        open={confirming}
        tone="warning"
        title={t('invite.router_confirm_title')}
        description={t('invite.router_confirm')}
        confirmLabel={t('invite.router_action')}
        onCancel={() => setConfirming(false)}
        onConfirm={() => void openPort()}
      />
    </div>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation modals extracted from ServerCard to keep card markup concise.
 * JA: ServerCard の行数を簡潔に保つため分離した強制停止・EULA・オンラインプレイヤー確認モーダル群。
 */

import ConfirmActionModal from '@/components/ConfirmActionModal'
import type { MinecraftServer } from '@/types'

interface ServerCardModalsProps {
  server: MinecraftServer
  actionLoading: string | null
  confirmKill: boolean
  confirmEula: boolean
  confirmPower: { action: 'stop' | 'restart'; count: number } | null
  t: (key: string, params?: Record<string, string | number>) => string
  onCancelKill: () => void
  onConfirmKill: () => void | Promise<void>
  onCancelEula: () => void
  onConfirmEula: () => void | Promise<void>
  onCancelPower: () => void
  onConfirmPower: () => void | Promise<void>
}

/**
 * EN: Render force-kill, quick EULA acceptance, and player-online power confirmation dialogs for ServerCard.
 * JA: ServerCard 向けの強制停止・クイック EULA 同意・オンラインプレイヤー警告モーダルを描画する。
 */
export default function ServerCardModals({
  server,
  actionLoading,
  confirmKill,
  confirmEula,
  confirmPower,
  t,
  onCancelKill,
  onConfirmKill,
  onCancelEula,
  onConfirmEula,
  onCancelPower,
  onConfirmPower,
}: ServerCardModalsProps) {
  const targetName = server.display_name || server.name
  const powerLabel = confirmPower?.action === 'restart' ? t('server.action.restart') : t('server.action.stop')
  return (
    <>
      <ConfirmActionModal
        open={confirmKill}
        tone="danger"
        title={t('server.action.force_kill')}
        description={t('server_detail.force_kill_confirm')}
        confirmLabel={t('server.action.force_kill')}
        loading={actionLoading === 'force_kill'}
        onCancel={onCancelKill}
        onConfirm={onConfirmKill}
      />
      <ConfirmActionModal
        open={confirmEula}
        tone="info"
        title={t('servers.accept_eula_quick')}
        description={t('servers.accept_eula_confirm', { name: targetName })}
        confirmLabel={t('servers.accept_eula_quick')}
        loading={actionLoading === 'eula'}
        onCancel={onCancelEula}
        onConfirm={onConfirmEula}
      />
      <ConfirmActionModal
        open={Boolean(confirmPower)}
        tone="warning"
        title={powerLabel}
        description={confirmPower ? t('server_detail.players_online_power_confirm', {
          name: targetName,
          count: confirmPower.count,
          action: powerLabel,
        }) : ''}
        confirmLabel={powerLabel}
        loading={Boolean(actionLoading)}
        onCancel={onCancelPower}
        onConfirm={onConfirmPower}
      />
    </>
  )
}

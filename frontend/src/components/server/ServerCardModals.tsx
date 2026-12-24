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
  confirmStart: boolean
  confirmPower: { action: 'stop' | 'restart'; count: number } | null
  t: (key: string, params?: Record<string, string | number>) => string
  onCancelKill: () => void
  onConfirmKill: () => void | Promise<void>
  onCancelEula: () => void
  onConfirmEula: () => void | Promise<void>
  onCancelStart: () => void
  onConfirmStart: () => void | Promise<void>
  onCancelPower: () => void
  onConfirmPower: () => void | Promise<void>
}

/**
 * EN: Confirmation dialogs shared by every place that can start, stop, or force-stop a server.
 * JA: サーバーを起動・停止・強制停止できるすべての場所で共有する確認ダイアログ。
 */
export default function ServerCardModals({
  server,
  actionLoading,
  confirmKill,
  confirmEula,
  confirmStart,
  confirmPower,
  t,
  onCancelKill,
  onConfirmKill,
  onCancelEula,
  onConfirmEula,
  onCancelStart,
  onConfirmStart,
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
        open={confirmStart}
        tone="warning"
        title={t('server_detail.start_during_backup_title')}
        description={t('server_detail.start_during_backup_desc')}
        confirmLabel={t('server_detail.start_during_backup_confirm')}
        onCancel={onCancelStart}
        onConfirm={onConfirmStart}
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

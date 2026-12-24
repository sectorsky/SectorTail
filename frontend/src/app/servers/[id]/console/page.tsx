'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Live server console terminal page (/servers/[id]/console) with streaming logs, quick commands, and lifecycle actions.
 * JA: リアルタイムログ表示、クイックコマンド、Tab 補完付き入力、および起動/停止操作を備えたサーバーコンソール画面。
 */

import { useParams } from 'next/navigation'
import { Download, Eraser, Trash2 } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import ConsoleInput from '@/components/console/ConsoleInput'
import ConsoleTabs from '@/components/console/ConsoleTabs'
import ConsoleViewer from '@/components/console/ConsoleViewer'
import QuickCommandBar from '@/components/console/QuickCommandBar'
import AppLayout from '@/components/layout/AppLayout'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useConsoleConnection } from '@/hooks/useConsoleConnection'
import { useConsoleMeta } from '@/hooks/useConsoleMeta'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { PERM } from '@/lib/permissions'

export default function ConsolePage() {
  const params = useParams()
  const serverId = params.id as string
  const { t } = useI18n()
  const { title: pageTitle } = useServerPageTitle(serverId, 'console.title')
  const { hasServerPermission } = useAuth()

  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const conn = useConsoleConnection(serverId, t)
  const { onlinePlayers } = useConsoleMeta(serverId, conn.serverStatus === 'running')

  const connection = conn.serverStopped
    ? { label: t('console.server_offline'), dot: 'bg-gray-400' }
    : conn.isTransitioning
      ? { label: t(`server.status.${conn.serverStatus ?? 'starting'}`), dot: 'bg-amber-500 animate-pulse' }
      : conn.connected
        ? { label: t('console.connected'), dot: 'bg-emerald-500' }
        : { label: t(conn.wsFallback ? 'console.delayed' : 'console.reconnecting'), dot: 'bg-amber-500 animate-pulse' }

  return (
    <AppLayout requiredPermission="server.console.read" title={pageTitle} maxWidth="wide">
      <div className="space-y-3 lg:flex lg:h-[calc(100vh-var(--shell-offset))] lg:flex-col lg:space-y-3">
        <div className="flex shrink-0 flex-wrap items-center gap-3">
          <ConsoleTabs serverId={serverId} active="live" />
          <span role="status" className="inline-flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-200">
            <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-full ${connection.dot}`} />
            {connection.label}
          </span>
        </div>

        <ConsoleViewer
          logs={conn.logs}
          serverStopped={conn.serverStopped}
          connected={conn.connected || conn.wsFallback}
          serverType={conn.serverType}
          extraActions={[
            { key: 'save', label: t('console.save_logs'), icon: Download, onSelect: conn.downloadLogs, disabled: conn.logs.length === 0 },
            { key: 'clear', label: t('console.clear_view'), icon: Eraser, onSelect: conn.clearLocalView },
            { key: 'clear_shared', label: t('console.clear_shared'), icon: Trash2, danger: true, onSelect: () => conn.setConfirmClearShared(true), hidden: !canConsoleWrite },
          ]}
        />

        {canConsoleWrite && (
          <>
            <QuickCommandBar
              serverId={serverId}
              serverType={conn.serverType}
              canSend={conn.canInteract}
              onRunCommand={(cmd) => void conn.handleSendCommand(cmd)}
            />
            <ConsoleInput
              serverId={serverId}
              serverType={conn.serverType}
              onlinePlayers={onlinePlayers}
              onSendCommand={(cmd) => void conn.handleSendCommand(cmd)}
              connected={conn.connected}
              canSend={conn.canInteract}
            />
          </>
        )}
      </div>

      <ConfirmActionModal
        open={conn.confirmClearShared}
        tone="warning"
        title={t('console.clear_shared')}
        description={t('console.clear_shared_confirm')}
        confirmLabel={t('console.clear_shared')}
        loading={conn.clearingShared}
        onCancel={() => conn.setConfirmClearShared(false)}
        onConfirm={conn.confirmClearSharedLogs}
      />
    </AppLayout>
  )
}

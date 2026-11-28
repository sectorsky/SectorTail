'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Live server console terminal page (/servers/[id]/console) with streaming logs, quick commands, and lifecycle actions.
 * JA: リアルタイムログ表示、クイックコマンド、Tab 補完付き入力、および起動/停止操作を備えたサーバーコンソール画面。
 */

import Link from 'next/link'
import { useParams } from 'next/navigation'
import { Download, FileText, Play, RefreshCw, RotateCcw, Square, Terminal, Trash2, Zap } from 'lucide-react'

import BackButton from '@/components/BackButton'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import ConsoleInput from '@/components/console/ConsoleInput'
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

  const canStart = hasServerPermission(PERM.LIFECYCLE_START, serverId)
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, serverId)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, serverId)
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, serverId)
  const canConsoleWrite = hasServerPermission(PERM.CONSOLE_WRITE, serverId)

  const conn = useConsoleConnection(serverId, t)
  const { onlinePlayers } = useConsoleMeta(serverId, conn.serverStatus === 'running')

  const startDisabledReason = !conn.metaLoaded
    ? t('common.loading')
    : !conn.jarReady
      ? t('console.start_disabled_no_jar')
      : !conn.eulaAccepted && !conn.isProxy
        ? t('console.start_disabled_no_eula')
        : ''

  return (
    <AppLayout requiredPermission="server.console.read" title={pageTitle} maxWidth="wide">
      <div className="space-y-3 lg:flex lg:h-[calc(100vh-8.5rem)] lg:flex-col lg:space-y-3">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-3">
            <BackButton serverId={serverId} />
            <Terminal size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">{t('console.title')}</h2>

            {conn.serverStopped ? (
              <span className="flex items-center gap-1.5 rounded-full bg-gray-100 px-3 py-1 text-xs font-bold text-gray-500 dark:bg-dream-surface dark:text-gray-400">
                <span className="h-1.5 w-1.5 rounded-full bg-gray-400" />
                {t('console.server_offline')}
              </span>
            ) : conn.isTransitioning ? (
              <span className="flex items-center gap-1.5 rounded-full bg-yellow-100 px-3 py-1 text-xs font-bold text-yellow-600 dark:bg-yellow-900/30 dark:text-yellow-400">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-yellow-400" />
                {t(`server.status.${conn.serverStatus ?? 'starting'}`)}
              </span>
            ) : (
              <span
                className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                  conn.connected
                    ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400'
                    : 'bg-yellow-100 text-yellow-600 dark:bg-yellow-900/30 dark:text-yellow-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 animate-pulse rounded-full ${
                    conn.connected ? 'bg-green-500' : 'bg-yellow-400'
                  }`}
                />
                {conn.connected ? t('console.connected') : conn.wsFallback ? t('console.ws_fallback') : t('console.reconnecting')}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {conn.serverStopped ? (
              canStart && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={conn.handleStart}
                    disabled={!!conn.actionLoading || Boolean(startDisabledReason)}
                    title={startDisabledReason || undefined}
                    className="btn-puffy btn-puffy-green flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50"
                  >
                    {conn.actionLoading === 'start' ? <RefreshCw size={12} className="animate-spin" /> : <Play size={12} />}
                    {t('server.action.start')}
                  </button>
                  {conn.metaLoaded && startDisabledReason && (
                    <span className="rounded-xl border border-amber-300/60 bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-700 dark:border-amber-600/40 dark:bg-amber-900/20 dark:text-amber-300">
                      {startDisabledReason}
                    </span>
                  )}
                </div>
              )
            ) : conn.isTransitioning ? (
              <>
                <span className="flex animate-pulse items-center gap-1.5 px-2 text-xs font-semibold text-gray-400">
                  <RefreshCw size={12} className="animate-spin" />
                  {t('server_detail.processing')}
                </span>
                {(conn.isStarting || conn.isStopping) && canForceKill && (
                  <button
                    type="button"
                    onClick={conn.handleForceStop}
                    disabled={conn.actionLoading === 'force_kill'}
                    className="btn-puffy btn-puffy-violet flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50"
                  >
                    {conn.actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />}
                    {t('server.action.force_kill')}
                  </button>
                )}
              </>
            ) : (
              <>
                {canStop && (
                  <button
                    type="button"
                    onClick={conn.handleStop}
                    disabled={!!conn.actionLoading || !conn.canInteract}
                    className="btn-puffy btn-puffy-pink flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50"
                  >
                    {conn.actionLoading === 'stop' ? <RefreshCw size={12} className="animate-spin" /> : <Square size={12} />}
                    {t('server.action.stop')}
                  </button>
                )}
                {canRestart && (
                  <button
                    type="button"
                    onClick={conn.handleRestart}
                    disabled={!!conn.actionLoading || !conn.canInteract}
                    className="btn-puffy flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50"
                  >
                    {conn.actionLoading === 'restart' ? <RefreshCw size={12} className="animate-spin" /> : <RotateCcw size={12} />}
                    {t('server.action.restart')}
                  </button>
                )}
                {canForceKill && (
                  <button
                    type="button"
                    onClick={conn.handleForceStop}
                    disabled={!!conn.actionLoading}
                    className="btn-puffy btn-puffy-violet flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50"
                  >
                    {conn.actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />}
                    {t('server.action.force_kill')}
                  </button>
                )}
              </>
            )}

            <Link
              href={`/servers/${serverId}/logs`}
              className="flex items-center gap-1.5 rounded-xl border border-pastel-blue/50 bg-pastel-blue/15 px-3 py-1.5 text-xs font-bold text-gray-700 shadow-btn transition-all hover:-translate-y-0.5 hover:bg-pastel-blue/25 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
            >
              <FileText size={13} />
              {t('console.open_log_archives')}
            </Link>

            <button
              type="button"
              onClick={conn.downloadLogs}
              disabled={conn.logs.length === 0}
              className="flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-400 transition-colors hover:bg-gray-100 disabled:opacity-50 dark:hover:bg-dream-surface"
            >
              <Download size={13} /> {t('console.save_logs')}
            </button>
            <button
              type="button"
              onClick={conn.clearLocalView}
              className="flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-500 transition-colors hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-dream-surface"
            >
              <Trash2 size={13} /> {t('console.clear_view')}
            </button>
            {canConsoleWrite && (
              <button
                type="button"
                onClick={() => conn.setConfirmClearShared(true)}
                className="flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-amber-600 transition-colors hover:bg-amber-50 dark:text-amber-300 dark:hover:bg-amber-900/20"
              >
                <Trash2 size={13} /> {t('console.clear_shared')}
              </button>
            )}
          </div>
        </div>

        <ConsoleViewer logs={conn.logs} serverStopped={conn.serverStopped} connected={conn.connected || conn.wsFallback} serverType={conn.serverType} />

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
        open={conn.confirmForceKill}
        tone="danger"
        title={t('server.action.force_kill')}
        description={t('server_detail.force_kill_confirm')}
        confirmLabel={t('server.action.force_kill')}
        loading={conn.actionLoading === 'force_kill'}
        onCancel={() => conn.setConfirmForceKill(false)}
        onConfirm={conn.executeForceStop}
      />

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

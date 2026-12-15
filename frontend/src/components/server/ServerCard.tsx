'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server card component displaying status, tags, selection, lifecycle actions, clone, and quick EULA acceptance.
 * JA: 稼働状態、タグ、選択チェック、確認付き電源操作、複製、およびクイック EULA 同意を提供するサーバーカード。
 */

import Link from 'next/link'
import { motion } from 'framer-motion'
import { Play, Square, RotateCcw, Settings, Terminal, RefreshCw, Trash2, Zap, Copy, FileCheck2, Ban, Download } from 'lucide-react'

import type { BgTask } from '@/hooks/useTaskPoller'
import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import ServerCardModals from '@/components/server/ServerCardModals'
import ServerIcon from '@/components/server/ServerIcon'
import { useServerCardActions } from '@/components/server/useServerCardActions'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { PERM } from '@/lib/permissions'
import { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  tasks?: BgTask[]
  selected?: boolean
  onToggleSelect?: () => void
  onTagClick?: (tag: string) => void
  onClone?: () => void
  onRefresh: () => void
  onDelete?: () => void
}

const STATUS_COLORS: Record<string, string> = {
  running: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
  stopped: 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
  starting: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400',
  stopping: 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400',
  crashed: 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400',
  lost: 'bg-purple-100 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400',
}

export default function ServerCard({
  server,
  tasks = [],
  selected = false,
  onToggleSelect,
  onTagClick,
  onClone,
  onRefresh,
  onDelete,
}: Props) {
  const { t } = useI18n()
  const { hasPermission, hasServerPermission } = useAuth()
  const canStart = hasServerPermission(PERM.LIFECYCLE_START, server.id)
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, server.id)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, server.id)
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, server.id)
  const canDelete = hasServerPermission(PERM.SERVER_DELETE, server.id)
  const canCreate = hasPermission(PERM.SERVER_CREATE)
  const canUpdateEula = hasServerPermission(PERM.SERVER_UPDATE, server.id)

  const {
    actionLoading,
    confirmKill,
    setConfirmKill,
    confirmEula,
    setConfirmEula,
    confirmPower,
    setConfirmPower,
    runLifecycle,
    requestStopOrRestart,
    executeForceKill,
    executeAcceptEula,
    executeCancelDownload,
    executeRetryDownload,
  } = useServerCardActions(server, onRefresh)

  const runningTask = tasks.find(
    (tk) => tk.server_id === server.id && (tk.status === 'running' || tk.status === 'cancelling') && (tk.type === 'download' || tk.type === 'install' || tk.type === 'import'),
  )
  const isInstalling = !!runningTask
  const canCancelDownload = isInstalling && (runningTask.type === 'download' || runningTask.type === 'install') && (canUpdateEula || canCreate)
  const canRetryDownload = !server.jar_ready && server.status === 'stopped' && !isInstalling && (canUpdateEula || canCreate)
  const statusColor = isInstalling
    ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400'
    : (STATUS_COLORS[server.status] ?? STATUS_COLORS.stopped)
  const statusLabel = isInstalling
    ? (runningTask.type === 'install' ? t('tasks.phase_installing') : runningTask.type === 'import' ? t('tasks.phase_extracting') : t('tasks.phase_downloading'))
    : (t(`server.status.${server.status}`) || server.status)
  const serverTypeLabel = t(`server.type.${server.server_type}`) || server.server_type
  const tags = server.tags || []

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -4, scale: 1.015 }}
      className={`card-puffy flex h-full flex-col p-5 transition-shadow hover:shadow-puffy-dark ${selected ? 'ring-2 ring-pastel-blue dark:ring-dream-neon-blue' : ''}`}
    >
      <div className="flex items-start gap-3">
        {onToggleSelect && (
          <input
            type="checkbox"
            checked={selected}
            onChange={onToggleSelect}
            aria-label={t('servers.select_server', { name: server.display_name || server.name })}
            className="mt-2 h-4 w-4 shrink-0 cursor-pointer accent-pink-500"
          />
        )}
        <Link href={`/servers/${server.id}`} className="block min-w-0 flex-1">
          <div className="flex items-start gap-3.5">
            <ServerIcon server={server} size={52} className="rounded-2xl" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="truncate text-lg font-black leading-none text-gray-800 dark:text-white">{server.display_name || server.name}</h3>
                  <p className="mt-0.5 font-mono text-xs text-gray-400">
                    {serverTypeLabel} {server.server_type === 'bedrock' ? (server.bedrock_version ? `· v${server.bedrock_version}` : `· ${t('server_detail.bedrock_latest') || 'Latest'}`) : (server.mc_version && `· ${server.mc_version}`)} · :{server.port}
                  </p>
                </div>
                <span className={`flex flex-shrink-0 items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${statusColor}`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${server.status === 'running' || isInstalling ? 'bg-green-500 animate-pulse' : server.status === 'crashed' ? 'bg-red-500 animate-pulse' : 'bg-current'}`} />
                  {statusLabel}
                </span>
              </div>

              {server.status === 'running' && !isInstalling && (
                <div className="mt-2 flex items-center gap-3 text-xs text-gray-500 dark:text-gray-400">
                  <span className="inline-flex items-center gap-1"><YumekawaIcon name="pin" tone="pink" size={13} />{t('server_detail.port')} {server.port}</span>
                  <span className="inline-flex items-center gap-1"><YumekawaIcon name="memory" tone="blue" size={13} />{server.max_memory}</span>
                </div>
              )}
              {server.status === 'lost' && <p className="mt-1 flex items-center gap-1 text-xs font-semibold text-purple-500"><YumekawaIcon name="warning" tone="purple" size={13} /><span>{t('servers.ghost_warning')}</span></p>}
              {!server.jar_ready && server.status === 'stopped' && !isInstalling && (
                <p className="mt-1 flex items-center gap-1 text-xs font-semibold text-yellow-600"><YumekawaIcon name="hourglass" tone="yellow" size={13} /><span>{server.server_type === 'bedrock' ? t('servers.bedrock_binary_loading') : `JAR ${t('common.loading')}`}</span></p>
              )}
            </div>
          </div>
        </Link>
      </div>

      {!server.eula_accepted && server.status !== 'lost' && (
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-amber-50/90 px-3 py-1.5 dark:bg-amber-500/10">
          <span className="flex items-center gap-1 text-xs font-semibold text-amber-600 dark:text-amber-300">
            <YumekawaIcon name="warning" tone="yellow" size={13} />
            EULA {t('server_detail.eula_status_no')}
          </span>
          {canUpdateEula && (
            <button
              type="button"
              onClick={() => setConfirmEula(true)}
              className="inline-flex items-center gap-1 rounded-xl bg-white px-2.5 py-0.5 text-[11px] font-black text-amber-700 shadow-xs hover:bg-amber-100 dark:bg-dream-surface dark:text-amber-200"
            >
              <FileCheck2 size={12} /> {t('servers.accept_eula_quick')}
            </button>
          )}
        </div>
      )}

      {tags.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1">
          {tags.slice(0, 3).map((tg) => (
            <button
              key={tg}
              type="button"
              onClick={() => onTagClick?.(tg)}
              className="rounded-full border border-pastel-blue/30 bg-pastel-blue/15 px-2 py-0.5 text-[10px] font-bold text-gray-700 hover:bg-pastel-blue/30 dark:border-dream-border dark:bg-dream-bg/70 dark:text-gray-200"
            >
              #{tg}
            </button>
          ))}
          {tags.length > 3 && <span className="text-[10px] font-bold text-gray-400">+{tags.length - 3}</span>}
        </div>
      )}

      <div className="mt-auto flex flex-wrap items-center gap-2 pt-4">
        {(server.status === 'stopped' || server.status === 'crashed') && !isInstalling && (canStart || canRetryDownload) ? (
          <div className="flex flex-wrap items-center gap-2">
            {canStart && (
              <button
                type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); void runLifecycle('start') }}
                disabled={!!actionLoading || !server.jar_ready || !server.eula_accepted}
                className="btn-puffy btn-puffy-green relative z-10 flex min-w-[80px] cursor-pointer items-center justify-center gap-1.5 rounded-2xl px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"
              >
                {actionLoading === 'start' ? <RefreshCw size={14} className="animate-spin" /> : <Play size={14} />}
                {actionLoading === 'start' ? t('server_detail.processing') : t('server.action.start')}
              </button>
            )}
            {canRetryDownload && (
              <button
                type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); void executeRetryDownload() }}
                disabled={!!actionLoading}
                className="btn-puffy relative z-10 flex cursor-pointer items-center justify-center gap-1.5 rounded-2xl px-3.5 py-2 text-xs font-bold text-blue-700 dark:text-dream-neon-blue disabled:opacity-50"
              >
                {actionLoading === 'retry_download' ? <RefreshCw size={14} className="animate-spin" /> : <Download size={14} />}
                {actionLoading === 'retry_download' ? t('server_detail.processing') : t('servers.retry_download')}
              </button>
            )}
          </div>
        ) : server.status === 'running' && !isInstalling && (canStop || canRestart || canForceKill) ? (
          <>
            {canStop && (
              <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); void requestStopOrRestart('stop') }} disabled={!!actionLoading}
                className="btn-puffy btn-puffy-pink relative z-10 flex min-w-[80px] cursor-pointer items-center justify-center gap-1.5 rounded-2xl px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50">
                {actionLoading === 'stop' ? <RefreshCw size={14} className="animate-spin" /> : <Square size={14} />}
                {actionLoading === 'stop' ? t('server_detail.processing') : t('server.action.stop')}
              </button>
            )}
            {canRestart && (
              <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); void requestStopOrRestart('restart') }} disabled={!!actionLoading}
                className="btn-puffy relative z-10 flex min-w-[90px] cursor-pointer items-center justify-center gap-1.5 rounded-2xl px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50">
                {actionLoading === 'restart' ? <RefreshCw size={14} className="animate-spin" /> : <RotateCcw size={14} />}
                {actionLoading === 'restart' ? t('server_detail.processing') : t('server.action.restart')}
              </button>
            )}
            {canForceKill && (
              <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); setConfirmKill(true) }} disabled={!!actionLoading}
                className="btn-puffy btn-puffy-violet relative z-10 flex min-w-[100px] cursor-pointer items-center justify-center gap-1.5 rounded-2xl px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50">
                {actionLoading === 'force_kill' ? <RefreshCw size={14} className="animate-spin" /> : <Zap size={14} />}
                {actionLoading === 'force_kill' ? t('server_detail.processing') : t('server.action.force_kill')}
              </button>
            )}
          </>
        ) : ((isInstalling || server.status === 'starting' || server.status === 'stopping') && (
          <div className="flex items-center gap-2">
            <span className="flex animate-pulse items-center gap-1.5 px-2 text-xs font-semibold text-gray-400">
              <RefreshCw size={12} className="animate-spin" /> {t('server_detail.processing')}
            </span>
            {canCancelDownload && (
              <button
                type="button"
                onClick={(e) => { e.preventDefault(); e.stopPropagation(); executeCancelDownload() }}
                disabled={actionLoading === 'cancel_download' || runningTask?.status === 'cancelling'}
                className="btn-puffy relative z-10 flex cursor-pointer items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-amber-600 dark:text-amber-300 disabled:opacity-50"
              >
                {actionLoading === 'cancel_download' || runningTask?.status === 'cancelling'
                  ? <RefreshCw size={12} className="animate-spin" />
                  : <Ban size={12} />}
                {actionLoading === 'cancel_download' || runningTask?.status === 'cancelling'
                  ? t('servers.cancelling_download')
                  : t('servers.cancel_download')}
              </button>
            )}
            {canForceKill && !isInstalling && (
              <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); setConfirmKill(true) }} disabled={actionLoading === 'force_kill'}
                className="btn-puffy btn-puffy-violet relative z-10 flex cursor-pointer items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-50">
                {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />}
                {t('server.action.force_kill')}
              </button>
            )}
          </div>
        ))}

        <div className="ml-auto flex gap-1">
          {canCreate && onClone && server.status !== 'lost' && (
            <button type="button" onClick={(e) => { e.preventDefault(); onClone() }} className="rounded-xl p-2 transition-colors hover:bg-pastel-blue/20" title={t('servers.clone_btn')}>
              <Copy size={16} className="text-gray-500 dark:text-gray-300" />
            </button>
          )}
          {canDelete && onDelete && (
            <button type="button" onClick={(e) => { e.preventDefault(); onDelete() }} className="rounded-xl p-2 transition-colors hover:bg-red-50 dark:hover:bg-red-900/30" title={t('servers.delete_modal_title')}>
              <Trash2 size={16} className="text-red-400" />
            </button>
          )}
          <Link href={`/servers/${server.id}/console`} className="rounded-xl p-2 transition-colors hover:bg-pastel-blue/20" title={t('server_detail.link_console')}>
            <Terminal size={16} className="text-gray-500 dark:text-gray-300" />
          </Link>
          <Link href={`/servers/${server.id}/settings`} className="rounded-xl p-2 transition-colors hover:bg-pastel-blue/20" title={t('server_detail.link_settings')}>
            <Settings size={16} className="text-gray-500 dark:text-gray-300" />
          </Link>
        </div>
      </div>

      <ServerCardModals
        server={server}
        actionLoading={actionLoading}
        confirmKill={confirmKill}
        confirmEula={confirmEula}
        confirmPower={confirmPower}
        t={t}
        onCancelKill={() => setConfirmKill(false)}
        onConfirmKill={executeForceKill}
        onCancelEula={() => setConfirmEula(false)}
        onConfirmEula={executeAcceptEula}
        onCancelPower={() => setConfirmPower(null)}
        onConfirmPower={async () => {
          if (!confirmPower) return
          const act = confirmPower.action
          setConfirmPower(null)
          await runLifecycle(act)
        }}
      />
    </motion.div>
  )
}

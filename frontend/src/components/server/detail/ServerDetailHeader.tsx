'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server detail header card displaying title, connection address copy badge, lifecycle buttons, and MOTD.
 * JA: サーバー名・接続アドレスコピー・ライフサイクルボタン・MOTD・基本概要を統括するヘッダーカード。
 */
import { useEffect, useState, type ReactNode } from 'react'
import { motion } from 'framer-motion'
import { Check, Copy, MessageSquare, Play, RotateCcw, Square, Zap } from 'lucide-react'
import toast from 'react-hot-toast'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import MotdPreview from '@/components/server/MotdPreview'
import ServerIcon from '@/components/server/ServerIcon'
import ServerDetailOverviewGrid from '@/components/server/detail/ServerDetailOverviewGrid'
import { serverApi } from '@/lib/api'
import { copyTextSafe, decodeStoredMotd, getConnectionAddress } from '@/lib/serverDetailFormat'
import { getCategoryByServerType, isProxyServerType } from '@/lib/serverTypes'
import { cn, SERVER_TYPE_COLORS } from '@/lib/utils'
import type { MinecraftServer, ServerStatusInfo } from '@/types'

const STATUS_COLORS: Record<string, string> = {
  running: 'text-green-500',
  stopped: 'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed: 'text-red-500',
  lost: 'text-orange-400',
}

function ActionButton({
  children,
  disabled,
  onClick,
  tone,
}: {
  children: ReactNode
  disabled?: boolean
  onClick: () => void
  tone: 'green' | 'pink' | 'default' | 'violet'
}) {
  const toneCls = {
    green: 'btn-puffy btn-puffy-green',
    pink: 'btn-puffy btn-puffy-pink',
    default: 'btn-puffy',
    violet: 'btn-puffy btn-puffy-violet',
  }
  return (
    <motion.button
      type="button"
      whileHover={{ scale: disabled ? 1 : 1.05 }}
      whileTap={{ scale: disabled ? 1 : 0.95 }}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        'flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50',
        toneCls[tone],
      )}
    >
      {children}
    </motion.button>
  )
}

interface ServerDetailHeaderProps {
  server: MinecraftServer
  liveStatus: ServerStatusInfo | null
  nowTick: number
  timezone: string
  locale: string
  actionLoading: null | 'start' | 'stop' | 'restart' | 'force_kill'
  runningTasksCount: number
  canStart: boolean
  canStop: boolean
  canRestart: boolean
  canForceKill: boolean
  onAction: (fn: () => Promise<unknown>, message: string, kind: 'start' | 'stop' | 'restart') => Promise<void>
  onRequestForceKill: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

/**
 * EN: Renders header identity, copyable server connect address, disabled-start tooltip, and KPI grid.
 * JA: サーバー識別子、接続先アドレスコピー、起動不可理由の隣接ツールチップ、および概要グリッドを描画。
 */
export default function ServerDetailHeader({
  server,
  liveStatus,
  nowTick,
  timezone,
  locale,
  actionLoading,
  runningTasksCount,
  canStart,
  canStop,
  canRestart,
  canForceKill,
  onAction,
  onRequestForceKill,
  t,
}: ServerDetailHeaderProps) {
  const [hostname, setHostname] = useState('')
  const [copiedAddr, setCopiedAddr] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (typeof window !== 'undefined') setHostname(window.location.hostname)
    }, 0)
    return () => window.clearTimeout(timer)
  }, [])

  const isRunning = server.status === 'running'
  const isStopped = ['stopped', 'crashed'].includes(server.status)
  const isStarting = server.status === 'starting'
  const isStopping = server.status === 'stopping'
  const isBedrock = server.server_type === 'bedrock'
  const isProxy = isProxyServerType(server.server_type)

  const connectAddress = getConnectionAddress(server.port, hostname, isBedrock)
  const startDisabledReason =
    !isProxy && !server.eula_accepted
      ? t('server_detail.start_disabled_eula')
      : !server.jar_ready
        ? t('server_detail.start_disabled_jar')
        : runningTasksCount > 0
          ? t('server_detail.start_disabled_task')
          : ''
  const isStartDisabled = Boolean(actionLoading) || Boolean(startDisabledReason)

  const handleCopyAddress = async () => {
    if (!connectAddress) return
    const ok = await copyTextSafe(connectAddress)
    if (ok) {
      setCopiedAddr(true)
      toast.success(t('server_detail.address_copied', { address: connectAddress }))
      window.setTimeout(() => setCopiedAddr(false), 1800)
    } else {
      toast.error(t('common.error'))
    }
  }

  return (
    <div className="card-puffy p-4 sm:p-6">
      <div className="flex flex-col justify-between gap-3 sm:gap-4 sm:flex-row sm:items-center">
        <div className="flex min-w-0 items-center gap-3 sm:gap-4">
          <ServerIcon server={server} size={56} className="rounded-3xl hidden sm:flex" />
          <ServerIcon server={server} size={48} className="rounded-3xl sm:hidden" />
          <div className="min-w-0">
            <h2 className="truncate text-lg font-black text-gray-800 dark:text-white sm:text-xl">
              {server.display_name || server.name}
            </h2>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <span className="rounded-full px-2 py-0.5 text-xs font-bold bg-pastel-blue/20 dark:bg-dream-bg text-gray-600 dark:text-gray-300 border border-pastel-blue/30 dark:border-dream-border">
                {t(`server.category.${server.category || getCategoryByServerType(server.server_type)}`)}
              </span>
              <span className={cn('rounded-full px-2 py-0.5 text-xs font-bold', SERVER_TYPE_COLORS[server.server_type])}>
                {t(`server.type.${server.server_type}`) || server.server_type}
              </span>
              <span className="text-xs text-gray-400">
                {isBedrock ? (server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.bedrock_latest')) : server.mc_version}
              </span>
              <span className={cn('inline-flex items-center gap-1.5 text-xs font-bold', STATUS_COLORS[server.status])}>
                <span className="inline-block w-2 h-2 rounded-full bg-current" aria-hidden="true" />
                {t(`server.status.${server.status}`) || server.status}
              </span>
              {connectAddress && (
                <button
                  type="button"
                  onClick={() => void handleCopyAddress()}
                  title={t('server_detail.copy_address_hint')}
                  className="inline-flex items-center gap-1 rounded-full border border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-surface px-2.5 py-0.5 font-mono text-[11px] font-bold text-gray-600 dark:text-gray-200 hover:bg-pastel-blue/20 transition-colors"
                >
                  <span>{connectAddress}</span>
                  {copiedAddr ? <Check size={11} className="text-emerald-500" /> : <Copy size={11} className="text-gray-400" />}
                </button>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 sm:shrink-0 sm:justify-end">
          {isStopped && canStart && (
            <div className="inline-flex items-center gap-1.5">
              <ActionButton
                disabled={isStartDisabled}
                onClick={() => void onAction(() => serverApi.start(server.id), t('server_detail.start_success'), 'start')}
                tone="green"
              >
                {actionLoading === 'start' ? <PuffySpinnerVisual sizeClass="w-3.5 h-3.5" /> : <Play size={12} />}
                <span>{t('server.action.start')}</span>
              </ActionButton>
              {startDisabledReason && <Tooltip text={startDisabledReason} />}
            </div>
          )}

          {isRunning && (canStop || canRestart || canForceKill) && (
            <>
              {canStop && (
                <ActionButton
                  disabled={Boolean(actionLoading)}
                  onClick={() => void onAction(() => serverApi.stop(server.id), t('server_detail.stop_success'), 'stop')}
                  tone="pink"
                >
                  {actionLoading === 'stop' ? <PuffySpinnerVisual sizeClass="w-3.5 h-3.5" /> : <Square size={12} />}
                  <span>{t('server.action.stop')}</span>
                </ActionButton>
              )}
              {canRestart && (
                <ActionButton
                  disabled={Boolean(actionLoading)}
                  onClick={() => void onAction(() => serverApi.restart(server.id), t('server_detail.restart_success'), 'restart')}
                  tone="default"
                >
                  {actionLoading === 'restart' ? <PuffySpinnerVisual sizeClass="w-3.5 h-3.5" /> : <RotateCcw size={12} />}
                  <span>{t('server.action.restart')}</span>
                </ActionButton>
              )}
              {canForceKill && (
                <ActionButton disabled={Boolean(actionLoading)} onClick={onRequestForceKill} tone="violet">
                  {actionLoading === 'force_kill' ? <PuffySpinnerVisual sizeClass="w-3.5 h-3.5" /> : <Zap size={12} />}
                  <span>{t('server.action.force_kill')}</span>
                </ActionButton>
              )}
            </>
          )}

          {(isStarting || isStopping) && (
            <>
              <span
                className="flex items-center gap-1.5 rounded-2xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-500 dark:bg-dream-surface dark:text-gray-300"
                title={isStarting ? t('server_detail.starting_hint') : undefined}
              >
                <PuffySpinnerVisual sizeClass="w-4 h-4" />
                <span>{t('server_detail.processing')}</span>
              </span>
              {canForceKill && (
                <ActionButton disabled={actionLoading === 'force_kill'} onClick={onRequestForceKill} tone="violet">
                  {actionLoading === 'force_kill' ? <PuffySpinnerVisual sizeClass="w-3.5 h-3.5" /> : <Zap size={12} />}
                  <span>{t('server.action.force_kill')}</span>
                </ActionButton>
              )}
            </>
          )}
        </div>
      </div>

      {!isProxy && (
        <div className="mt-3 max-w-2xl sm:mt-4">
          <div className="mb-1.5 flex items-center gap-1.5">
            <MessageSquare size={12} className="text-gray-400 dark:text-gray-500" />
            <span className="text-[11px] font-bold uppercase tracking-wider text-gray-500 dark:text-gray-400">
              {isBedrock ? t('server_detail.motd_title_bedrock') : t('server_detail.motd_title_java')}
            </span>
          </div>
          <MotdPreview
            text={decodeStoredMotd(server.motd || '', isBedrock)}
            placeholder={t('server_detail.motd_empty')}
            variant="inline"
          />
        </div>
      )}

      <ServerDetailOverviewGrid
        server={server}
        liveStatus={liveStatus}
        nowTick={nowTick}
        timezone={timezone}
        locale={locale}
        t={t}
      />
    </div>
  )
}

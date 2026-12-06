'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Card displaying a single managed tunnel endpoint with masked secret badge, public address, and start/stop controls.
 * JA: シークレットマスク表示・公開アドレス・起動/停止操作を備えた単一トンネルエンドポイント表示カード。
 */

import React from 'react'
import { Play, Square, Edit3, Trash2, KeyRound, Copy, ExternalLink } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { translateI18nText } from '@/lib/utils'
import type { TunnelEndpoint } from '@/lib/api/network'

interface TunnelEndpointCardProps {
  endpoint: TunnelEndpoint
  serverName?: string
  busy: boolean
  onToggleRun: () => void
  onEdit: () => void
  onDelete: () => void
}

export default function TunnelEndpointCard({
  endpoint,
  serverName,
  busy,
  onToggleRun,
  onEdit,
  onDelete,
}: TunnelEndpointCardProps) {
  const { t } = useI18n()
  const isRunning = endpoint.status === 'running'
  const isHttpsLink = /^https?:\/\//i.test(endpoint.public_address || '')

  const copyAddress = async () => {
    if (!endpoint.public_address) return
    try {
      await navigator.clipboard.writeText(endpoint.public_address)
      toast.success(t('network.tunnels.copied_address'))
    } catch {
      toast.error(t('common.error'))
    }
  }

  return (
    <div className="flex flex-col justify-between gap-3 rounded-xl border border-pastel-blue/25 bg-white/80 p-4 dark:border-dream-border dark:bg-dream-bg sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="truncate font-black text-gray-800 dark:text-white">
            {endpoint.name}
          </span>
          <span className="rounded-full bg-pastel-blue/25 px-2 py-0.5 text-[11px] font-black uppercase text-blue-700 dark:bg-dream-surface dark:text-dream-neon-blue">
            {endpoint.provider}
          </span>
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
              isRunning
                ? 'bg-pastel-green/40 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                : endpoint.status === 'error'
                  ? 'bg-pastel-pink/40 text-rose-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                  : 'bg-pastel-blue/20 text-gray-600 dark:bg-dream-surface dark:text-gray-300'
            }`}
          >
            {t(`network.tunnels.status_${endpoint.status || 'stopped'}`)}
          </span>
          {endpoint.has_secret && (
            <span className="inline-flex items-center gap-1 rounded-full bg-pastel-purple/30 px-2 py-0.5 text-[11px] font-bold text-purple-700 dark:bg-dream-surface dark:text-dream-neon-pink">
              <KeyRound size={11} />
              <span>{t('network.tunnels.secret_configured')}</span>
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-bold text-gray-500 dark:text-gray-400">
          <span>
            {endpoint.target_type === 'panel'
              ? t('network.tunnels.target_panel')
              : `${t('network.tunnels.target_server')}: ${serverName || endpoint.server_id || '-'}`}
          </span>
          <span className="font-mono">
            {endpoint.protocol.toUpperCase()} : {endpoint.local_port}
          </span>
          {endpoint.auto_start && <span>{t('network.tunnels.auto_start_badge')}</span>}
        </div>

        {endpoint.public_address && (
          <div className="flex flex-wrap items-center gap-2 pt-0.5">
            <span className="rounded-lg bg-pastel-green/25 px-2 py-0.5 font-mono text-xs font-bold text-emerald-800 dark:bg-dream-neon-green/15 dark:text-dream-neon-green">
              {endpoint.public_address}
            </span>
            <button
              type="button"
              onClick={() => void copyAddress()}
              className="btn-puffy p-1 text-gray-700 dark:text-gray-800"
              title={t('common.copy')}
            >
              <Copy size={12} />
            </button>
            {isHttpsLink && (
              <a
                href={endpoint.public_address}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 hover:underline dark:text-dream-neon-blue"
              >
                <ExternalLink size={12} />
              </a>
            )}
          </div>
        )}

        {endpoint.last_error && (
          <p className="text-xs font-bold text-rose-600 dark:text-dream-neon-pink">
            {translateI18nText(endpoint.last_error, t)}
          </p>
        )}
      </div>

      <div className="flex flex-shrink-0 items-center justify-end gap-1.5">
        <button
          type="button"
          disabled={busy}
          onClick={onToggleRun}
          className={`btn-puffy flex items-center gap-1 px-3 py-1.5 text-xs font-black disabled:opacity-50 ${
            isRunning
              ? 'btn-puffy-pink text-gray-800 dark:text-gray-900'
              : 'btn-puffy-green text-gray-800 dark:text-gray-900'
          }`}
        >
          {isRunning ? <Square size={13} /> : <Play size={13} />}
          <span>{isRunning ? t('network.tunnels.stop_btn') : t('network.tunnels.start_btn')}</span>
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onEdit}
          className="btn-puffy p-2 text-gray-700 disabled:opacity-50 dark:text-gray-900"
          title={t('common.edit')}
        >
          <Edit3 size={15} />
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={onDelete}
          className="btn-puffy p-2 text-rose-700 disabled:opacity-50 dark:text-rose-900"
          title={t('common.delete')}
        >
          <Trash2 size={15} />
        </button>
      </div>
    </div>
  )
}

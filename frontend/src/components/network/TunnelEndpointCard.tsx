'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One tunnel: what it opens, the address to share, and whether it is connected.
 * JA: トンネル 1 件分の表示。何を公開しているか、伝える接続先、つながっているかどうかを示す。
 */
import { ExternalLink, Pencil, Play, Square, Trash2 } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import CopyAddress from '@/components/ui/CopyAddress'
import StatusPill from '@/components/ui/StatusPill'
import { useI18n } from '@/contexts/I18nContext'
import type { TunnelEndpoint } from '@/lib/api/network'
import { translateI18nText } from '@/lib/utils'

const PILL = { running: 'running', error: 'crashed' } as Record<string, string>

interface TunnelEndpointCardProps {
  endpoint: TunnelEndpoint
  serverName?: string
  busy: boolean
  onToggleRun: () => void
  onEdit: () => void
  onDelete: () => void
}

export default function TunnelEndpointCard({ endpoint, serverName, busy, onToggleRun, onEdit, onDelete }: TunnelEndpointCardProps) {
  const { t } = useI18n()
  const running = endpoint.status === 'running'
  const address = endpoint.public_address
  const facts = [
    endpoint.target_type === 'panel' ? t('network.tunnels.target_panel') : serverName || endpoint.server_id || t('common.unknown'),
    endpoint.provider,
    `${endpoint.protocol.toUpperCase()} ${endpoint.local_port}`,
    endpoint.has_secret && t('network.tunnels.secret_configured'),
    endpoint.auto_start && t('network.tunnels.auto_start_badge'),
  ].filter(Boolean)

  return (
    <li className="space-y-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 basis-52">
          <h3 className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-base font-extrabold text-gray-800 dark:text-white">
            <span className="break-words">{endpoint.name}</span>
            <StatusPill status={PILL[endpoint.status] ?? 'stopped'} label={t(`network.tunnels.status_${endpoint.status || 'stopped'}`)} />
          </h3>
          <p className="mt-1 text-sm text-gray-600 dark:text-gray-300">{facts.join(' / ')}</p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" disabled={busy} onClick={onToggleRun} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50">
            {running ? <Square size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />}
            {t(running ? 'network.tunnels.stop_btn' : 'network.tunnels.start_btn')}
          </button>
          <ActionMenu
            label={t('network.tunnels.more_actions', { name: endpoint.name })}
            items={[
              { key: 'edit', label: t('common.edit'), icon: Pencil, onSelect: onEdit, disabled: busy },
              { key: 'open', label: t('network.tunnels.open_address'), icon: ExternalLink, href: address, external: true, hidden: !/^https?:\/\//i.test(address || '') },
              { key: 'delete', label: t('common.delete'), icon: Trash2, onSelect: onDelete, danger: true, disabled: busy },
            ]}
          />
        </div>
      </div>
      {address && <CopyAddress label={t('network.tunnels.address')} address={address} />}
      {endpoint.last_error && <p role="alert" className="break-words text-sm font-bold text-red-700 dark:text-red-300">{translateI18nText(endpoint.last_error, t)}</p>}
    </li>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog creating or updating playit.gg, cloudflared, and frpc tunnel configurations safely.
 * JA: playit.gg・cloudflared・frpc トンネルエンドポイントの新規登録・編集を行うモーダルダイアログ。
 */

import React, { useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import type { MinecraftServer } from '@/types'
import type {
  TunnelEndpoint,
  TunnelEndpointPayload,
  TunnelProvider,
} from '@/lib/api/network'

interface TunnelFormModalProps {
  initial: TunnelEndpoint | null
  servers: MinecraftServer[]
  saving: boolean
  onSave: (payload: TunnelEndpointPayload) => Promise<void>
  onClose: () => void
}

export default function TunnelFormModal({
  initial,
  servers,
  saving,
  onSave,
  onClose,
}: TunnelFormModalProps) {
  const { t } = useI18n()
  const [name, setName] = useState(initial?.name || '')
  const [provider, setProvider] = useState<TunnelProvider>(initial?.provider || 'playit')
  const [targetType, setTargetType] = useState<'server' | 'panel'>(initial?.target_type || 'server')
  const [serverId, setServerId] = useState(initial?.server_id || servers[0]?.id || '')
  const [protocol, setProtocol] = useState<'tcp' | 'udp' | 'both' | 'https'>(initial?.protocol || 'tcp')
  const [localPort, setLocalPort] = useState<number>(initial?.local_port || 25565)
  const [autoStart, setAutoStart] = useState<boolean>(initial?.auto_start || false)
  const [secretInput, setSecretInput] = useState('')
  const [cfHostname, setCfHostname] = useState(String(initial?.config_summary?.hostname || ''))
  const [frpAddr, setFrpAddr] = useState(String(initial?.config_summary?.server_addr || ''))
  const [frpPort, setFrpPort] = useState<number>(Number(initial?.config_summary?.server_port || 7000))
  const [frpRemotePort, setFrpRemotePort] = useState<number>(
    Number(initial?.config_summary?.remote_port || initial?.local_port || 25565),
  )

  const handleServerChange = (nextSid: string) => {
    setServerId(nextSid)
    const found = servers.find((s) => s.id === nextSid)
    if (found && !initial) {
      setLocalPort(found.port)
      setFrpRemotePort(found.port)
      setProtocol(found.server_type === 'bedrock' ? 'udp' : 'tcp')
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const config: Record<string, unknown> = {}
    if (provider === 'playit') {
      if (secretInput.trim()) config.secret = secretInput.trim()
    } else if (provider === 'cloudflared') {
      if (secretInput.trim()) config.token = secretInput.trim()
      if (cfHostname.trim()) config.hostname = cfHostname.trim()
    } else if (provider === 'frpc') {
      config.server_addr = frpAddr.trim()
      config.server_port = Number(frpPort) || 7000
      config.remote_port = Number(frpRemotePort) || localPort
      if (secretInput.trim()) config.auth_token = secretInput.trim()
    }

    await onSave({
      name: name.trim(),
      provider,
      target_type: targetType,
      server_id: targetType === 'server' ? serverId || null : null,
      protocol,
      local_port: Number(localPort) || 25565,
      enabled: true,
      auto_start: autoStart,
      config,
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.96 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.96 }}
        className="card-puffy max-h-[90vh] w-full max-w-lg overflow-y-auto p-6"
      >
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-black text-gray-800 dark:text-white">
            {initial ? t('network.tunnels.edit_title') : t('network.tunnels.create_title')}
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-1 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
            aria-label={t('common.close')}
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3 text-xs font-bold">
          <div>
            <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_name')}</label>
            <input
              required
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_provider')}</label>
              <select
                disabled={Boolean(initial)}
                value={provider}
                onChange={(e) => setProvider(e.target.value as TunnelProvider)}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 disabled:opacity-60 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                <option value="playit">playit.gg</option>
                <option value="cloudflared">cloudflared</option>
                <option value="frpc">frpc (FRP)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_target')}</label>
              <select
                value={targetType}
                onChange={(e) => {
                  const next = e.target.value as 'server' | 'panel'
                  setTargetType(next)
                  if (next === 'panel') {
                    setProtocol('https')
                    setLocalPort(11443)
                  }
                }}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                <option value="server">{t('network.tunnels.target_server')}</option>
                <option value="panel">{t('network.tunnels.target_panel')}</option>
              </select>
            </div>
          </div>

          {targetType === 'server' && (
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.target_server')}</label>
              <select
                value={serverId}
                onChange={(e) => handleServerChange(e.target.value)}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                {servers.map((srv) => (
                  <option key={srv.id} value={srv.id}>
                    {srv.display_name || srv.name} ({srv.port})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_protocol')}</label>
              <select
                value={protocol}
                onChange={(e) => setProtocol(e.target.value as 'tcp' | 'udp' | 'both' | 'https')}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              >
                <option value="tcp">TCP</option>
                <option value="udp">UDP</option>
                <option value="both">TCP + UDP</option>
                <option value="https">HTTPS</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_local_port')}</label>
              <input
                required
                type="number"
                min={1}
                max={65535}
                value={localPort}
                onChange={(e) => setLocalPort(Number(e.target.value))}
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              />
            </div>
          </div>

          {provider === 'frpc' && (
            <div className="grid grid-cols-3 gap-2">
              <div className="col-span-3 sm:col-span-1">
                <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_frp_addr')}</label>
                <input
                  required
                  type="text"
                  value={frpAddr}
                  onChange={(e) => setFrpAddr(e.target.value)}
                  className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_frp_port')}</label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={frpPort}
                  onChange={(e) => setFrpPort(Number(e.target.value))}
                  className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_remote_port')}</label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={frpRemotePort}
                  onChange={(e) => setFrpRemotePort(Number(e.target.value))}
                  className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
              </div>
            </div>
          )}

          {provider === 'cloudflared' && (
            <div>
              <label className="mb-1 block text-gray-600 dark:text-gray-300">{t('network.tunnels.field_cf_hostname')}</label>
              <input
                type="text"
                value={cfHostname}
                onChange={(e) => setCfHostname(e.target.value)}
                placeholder="mc.example.com"
                className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
              />
            </div>
          )}

          <div>
            <label className="mb-1 block text-gray-600 dark:text-gray-300">
              {t('network.tunnels.field_secret')}
            </label>
            <input
              type="password"
              value={secretInput}
              onChange={(e) => setSecretInput(e.target.value)}
              placeholder={initial?.has_secret ? t('network.tunnels.secret_keep_placeholder') : ''}
              className="w-full rounded-xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            />
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 text-gray-700 dark:text-gray-200">
            <input
              type="checkbox"
              checked={autoStart}
              onChange={(e) => setAutoStart(e.target.checked)}
              className="rounded border-pastel-blue/50"
            />
            <span>{t('network.tunnels.field_auto_start')}</span>
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="btn-puffy px-4 py-2 text-gray-700 disabled:opacity-50 dark:text-gray-800"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="btn-puffy btn-puffy-green flex items-center gap-1.5 px-4 py-2 font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
            >
              {saving && <LoadingSpinner size="sm" />}
              <span>{t('common.save')}</span>
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  )
}

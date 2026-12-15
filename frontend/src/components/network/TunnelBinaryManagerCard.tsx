'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tunnel binary discovery and SHA-256 verified installation card for playit, cloudflared, and frpc.
 * JA: playit・cloudflared・frpc トンネルバイナリの検出状況確認および SHA-256 検証付き導入カード。
 */

import React, { useCallback, useEffect, useState } from 'react'
import { Download, ExternalLink, PackageCheck, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import {
  networkApi,
  type TunnelBinaryStatus,
  type TunnelProvider,
} from '@/lib/api/network'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

interface TunnelBinaryManagerCardProps {
  onBinariesChanged?: () => void
}

export default function TunnelBinaryManagerCard({ onBinariesChanged }: TunnelBinaryManagerCardProps) {
  const { t } = useI18n()
  const [binaries, setBinaries] = useState<TunnelBinaryStatus[]>([])
  const [loading, setLoading] = useState(true)
  const [installingProvider, setInstallingProvider] = useState<TunnelProvider | null>(null)

  const loadBinaries = useCallback(async () => {
    setLoading(true)
    try {
      const res = await networkApi.listBinaries()
      setBinaries(res.data || [])
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void loadBinaries()
  }, [loadBinaries])

  const handleInstall = async (provider: TunnelProvider) => {
    setInstallingProvider(provider)
    try {
      await networkApi.installBinary(provider)
      toast.success(t('network.tunnels.binary_installed', { provider }))
      await loadBinaries()
      onBinariesChanged?.()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setInstallingProvider(null)
    }
  }

  return (
    <div className="card-puffy space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="rounded-xl bg-pastel-pink/30 p-2 text-rose-600 dark:bg-dream-surface dark:text-dream-neon-pink">
            <PackageCheck size={20} />
          </div>
          <div>
            <h3 className="text-base font-black text-gray-800 dark:text-white">
              {t('network.tunnels.binaries_title')}
            </h3>
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
              {t('network.tunnels.binaries_desc')}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void loadBinaries()}
          disabled={loading}
          className="btn-puffy flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-50 dark:text-gray-900"
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          <span>{t('common.refresh')}</span>
        </button>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {binaries.map((item) => (
            <div
              key={item.provider}
              className="flex flex-col justify-between gap-3 rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3.5 dark:border-dream-border dark:bg-dream-bg"
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-black uppercase text-gray-800 dark:text-white">
                    {item.provider}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
                      item.installed
                        ? 'bg-pastel-green/40 text-emerald-700 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                        : 'bg-pastel-pink/40 text-rose-700 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                    }`}
                  >
                    {t(`network.tunnels.source_${item.source}`)}
                  </span>
                </div>
                {item.path && (
                  <p className="truncate font-mono text-[11px] font-semibold text-gray-500 dark:text-gray-400" title={item.path}>
                    {item.path}
                  </p>
                )}
                {item.platform_note && (
                  <p className="text-[11px] font-bold text-amber-700 dark:text-amber-300">
                    {t(item.platform_note)}
                  </p>
                )}
              </div>

              <div className="flex items-center justify-between gap-2">
                {/^https?:\/\//i.test(item.official_url) && (
                  <a
                    href={item.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 hover:underline dark:text-dream-neon-blue"
                  >
                    <span>{t('network.tunnels.official_docs')}</span>
                    <ExternalLink size={12} />
                  </a>
                )}

                {item.installable && item.source !== 'system_path' && (
                  <button
                    type="button"
                    disabled={installingProvider !== null}
                    onClick={() => void handleInstall(item.provider)}
                    className="btn-puffy flex items-center gap-1.5 px-3 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
                  >
                    {installingProvider === item.provider ? (
                      <LoadingSpinner size="sm" />
                    ) : (
                      <Download size={13} />
                    )}
                    <span>
                      {item.installed
                        ? t('network.tunnels.reinstall_binary')
                        : t('network.tunnels.install_binary')}
                    </span>
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

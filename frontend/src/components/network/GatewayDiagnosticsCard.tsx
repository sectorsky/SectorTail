'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: LAN gateway UPnP/NAT-PMP diagnostics, CGNAT/container alerts, and panel UPnP configuration card.
 * JA: LAN ルーター UPnP/NAT-PMP 診断、CGNAT・コンテナ注意喚起、および管理パネル UPnP 設定カード。
 */

import React, { useCallback, useEffect, useState } from 'react'
import { Router, RefreshCw, AlertTriangle, CheckCircle2, XCircle, Save } from 'lucide-react'
import toast from 'react-hot-toast'

import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  networkApi,
  type GatewayDiagnostics,
  type NetworkSettings,
} from '@/lib/api/network'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

export default function GatewayDiagnosticsCard() {
  const { t } = useI18n()
  const [diag, setDiag] = useState<GatewayDiagnostics | null>(null)
  const [settings, setSettings] = useState<NetworkSettings>({
    panel_upnp_enabled: false,
    lease_seconds: 3600,
  })
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [saving, setSaving] = useState(false)

  const loadAll = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true)
    else setLoading(true)
    try {
      const [dRes, sRes] = await Promise.all([
        networkApi.getDiagnostics(),
        networkApi.getSettings(),
      ])
      setDiag(dRes.data)
      setSettings(sRes.data)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [t])

  useEffect(() => {
    void loadAll(false)
  }, [loadAll])

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const res = await networkApi.updateSettings(settings)
      setSettings(res.data)
      toast.success(t('network.upnp.settings_saved'))
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="card-puffy space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="rounded-xl bg-pastel-blue/25 p-2 text-blue-600 dark:bg-dream-surface dark:text-dream-neon-blue">
            <Router size={20} />
          </div>
          <div>
            <h3 className="text-base font-black text-gray-800 dark:text-white">
              {t('network.diag.title')}
            </h3>
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
              {t('network.diag.subtitle')}
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={refreshing || loading}
          onClick={() => void loadAll(true)}
          className="btn-puffy flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-50 dark:text-gray-900"
        >
          <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} />
          <span>{t('network.diag.recheck_btn')}</span>
        </button>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : (
        <>
          {diag && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg">
                <div className="text-[11px] font-bold text-gray-500 dark:text-gray-400">
                  {t('network.diag.upnp_status')}
                </div>
                <div className="mt-1 flex items-center gap-1.5 text-sm font-black text-gray-800 dark:text-white">
                  {diag.upnp_available ? (
                    <CheckCircle2 size={16} className="text-emerald-600 dark:text-dream-neon-green" />
                  ) : (
                    <XCircle size={16} className="text-rose-500 dark:text-dream-neon-pink" />
                  )}
                  <span>
                    {diag.upnp_available ? t('network.diag.available') : t('network.diag.unavailable')}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg">
                <div className="text-[11px] font-bold text-gray-500 dark:text-gray-400">
                  {t('network.diag.natpmp_status')}
                </div>
                <div className="mt-1 flex items-center gap-1.5 text-sm font-black text-gray-800 dark:text-white">
                  {diag.natpmp_available ? (
                    <CheckCircle2 size={16} className="text-emerald-600 dark:text-dream-neon-green" />
                  ) : (
                    <XCircle size={16} className="text-rose-500 dark:text-dream-neon-pink" />
                  )}
                  <span>
                    {diag.natpmp_available ? t('network.diag.available') : t('network.diag.unavailable')}
                  </span>
                </div>
              </div>

              <div className="rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg">
                <div className="text-[11px] font-bold text-gray-500 dark:text-gray-400">
                  {t('network.diag.gateway_lan')}
                </div>
                <div className="mt-1 truncate font-mono text-xs font-bold text-gray-800 dark:text-white">
                  {diag.gateway_ip || t('common.unknown')} / {diag.local_lan_ip || t('common.unknown')}
                </div>
              </div>

              <div className="rounded-xl border border-pastel-blue/25 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg">
                <div className="text-[11px] font-bold text-gray-500 dark:text-gray-400">
                  {t('network.diag.external_ip')}
                </div>
                <div className="mt-1 truncate font-mono text-xs font-bold text-gray-800 dark:text-white">
                  {diag.external_ip || t('common.unknown')}
                </div>
              </div>
            </div>
          )}

          {diag && diag.guidance_keys.length > 0 && (
            <div className="space-y-2">
              {diag.guidance_keys.map((gk) => (
                <div
                  key={gk}
                  className="flex items-start gap-2 rounded-xl border border-amber-300/60 bg-amber-50/70 p-3 text-xs font-bold text-amber-800 dark:border-amber-500/30 dark:bg-amber-950/30 dark:text-amber-200"
                >
                  <AlertTriangle size={15} className="mt-0.5 flex-shrink-0" />
                  <span>{t(gk)}</span>
                </div>
              ))}
            </div>
          )}

          <form
            onSubmit={(e) => void handleSaveSettings(e)}
            className="flex flex-col gap-3 border-t border-pastel-blue/20 pt-4 dark:border-dream-border sm:flex-row sm:items-center sm:justify-between"
          >
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-bold text-gray-700 dark:text-gray-200">
              <input
                type="checkbox"
                checked={settings.panel_upnp_enabled}
                onChange={(e) =>
                  setSettings((prev) => ({ ...prev, panel_upnp_enabled: e.target.checked }))
                }
                className="rounded border-pastel-blue/50"
              />
              <span>{t('network.upnp.panel_toggle')}</span>
              <Tooltip variant="warning" text={t('network.upnp.panel_toggle_tip')} />
            </label>

            <div className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-1.5 text-xs font-bold text-gray-600 dark:text-gray-300">
                <span>{t('network.upnp.lease_seconds')}</span>
                <Tooltip text={t('network.upnp.lease_seconds_tip')} />
                <input
                  type="number"
                  min={300}
                  max={86400}
                  value={settings.lease_seconds}
                  onChange={(e) =>
                    setSettings((prev) => ({
                      ...prev,
                      lease_seconds: Number(e.target.value) || 3600,
                    }))
                  }
                  className="w-24 rounded-xl border border-pastel-blue/40 bg-white/90 px-2.5 py-1 text-xs font-bold text-gray-800 dark:border-dream-border dark:bg-dream-bg dark:text-white"
                />
              </label>

              <button
                type="submit"
                disabled={saving}
                className="btn-puffy btn-puffy-green flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-black text-gray-800 disabled:opacity-50 dark:text-gray-900"
              >
                <Save size={14} />
                <span>{t('common.save')}</span>
              </button>
            </div>
          </form>
        </>
      )}
    </div>
  )
}

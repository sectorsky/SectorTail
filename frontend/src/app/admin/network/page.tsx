'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Administrator Network & Tunneling console (/admin/network) managing UPnP/NAT-PMP diagnostics and external tunnels.
 * JA: 管理者向けネットワーク・トンネリング管理コンソール (/admin/network)。UPnP 診断および外部トンネルを制御する。
 */

import React, { useCallback, useEffect, useState } from 'react'
import { AnimatePresence } from 'framer-motion'
import { Globe, Plus, Network } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import GatewayDiagnosticsCard from '@/components/network/GatewayDiagnosticsCard'
import TunnelBinaryManagerCard from '@/components/network/TunnelBinaryManagerCard'
import TunnelEndpointCard from '@/components/network/TunnelEndpointCard'
import TunnelFormModal from '@/components/network/TunnelFormModal'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import {
  networkApi,
  type TunnelEndpoint,
  type TunnelEndpointPayload,
} from '@/lib/api/network'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

export default function AdminNetworkPage() {
  const { t } = useI18n()
  const [tunnels, setTunnels] = useState<TunnelEndpoint[]>([])
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<TunnelEndpoint | null>(null)
  const [saving, setSaving] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<TunnelEndpoint | null>(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [tRes, sRes] = await Promise.all([
        networkApi.listTunnels(),
        serverApi.list(),
      ])
      setTunnels(tRes.data || [])
      setServers(Array.isArray(sRes.data) ? sRes.data : [])
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const serverNameById = Object.fromEntries(
    servers.map((s) => [s.id, s.display_name || s.name]),
  )

  const handleSaveModal = async (payload: TunnelEndpointPayload) => {
    setSaving(true)
    try {
      if (editing) {
        await networkApi.updateTunnel(editing.id, payload)
        toast.success(t('network.tunnels.updated_msg'))
      } else {
        await networkApi.createTunnel(payload)
        toast.success(t('network.tunnels.created_msg'))
      }
      setModalOpen(false)
      setEditing(null)
      await loadData()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setSaving(false)
    }
  }

  const handleToggleRun = async (ep: TunnelEndpoint) => {
    setBusyId(ep.id)
    try {
      if (ep.status === 'running') {
        await networkApi.stopTunnel(ep.id)
        toast.success(t('network.tunnels.stopped_msg'))
      } else {
        await networkApi.startTunnel(ep.id)
        toast.success(t('network.tunnels.started_msg'))
      }
      await loadData()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusyId(null)
    }
  }

  const handleConfirmDelete = async () => {
    if (!pendingDelete) return
    setBusyId(pendingDelete.id)
    try {
      await networkApi.deleteTunnel(pendingDelete.id)
      toast.success(t('network.tunnels.deleted_msg'))
      setPendingDelete(null)
      await loadData()
    } catch (err) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('common.error'), t))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <AppLayout title={t('nav.network')} adminOnly maxWidth="standard">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-2xl font-black text-gray-800 dark:text-white">
            <Globe className="text-blue-600 dark:text-dream-neon-blue" />
            <span>{t('nav.network')}</span>
          </h2>
        </div>

        <GatewayDiagnosticsCard />
        <TunnelBinaryManagerCard />

        <div className="card-puffy space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="rounded-xl bg-pastel-green/35 p-2 text-emerald-700 dark:bg-dream-surface dark:text-dream-neon-green">
                <Network size={20} />
              </div>
              <div>
                <h3 className="text-base font-black text-gray-800 dark:text-white">
                  {t('network.tunnels.list_title')}
                </h3>
                <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                  {t('network.tunnels.list_desc')}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => {
                setEditing(null)
                setModalOpen(true)
              }}
              className="btn-puffy flex items-center gap-1.5 px-3.5 py-2 text-xs font-black text-gray-800 shadow-btn dark:text-gray-900"
            >
              <Plus size={14} />
              <span>{t('network.tunnels.add_btn')}</span>
            </button>
          </div>

          {loading ? (
            <LoadingSpinner size="sm" className="py-8" />
          ) : tunnels.length === 0 ? (
            <div className="rounded-xl border border-dashed border-pastel-blue/40 p-8 text-center text-xs font-bold text-gray-500 dark:border-dream-border dark:text-gray-400">
              {t('network.tunnels.empty')}
            </div>
          ) : (
            <div className="space-y-2.5">
              {tunnels.map((ep) => (
                <TunnelEndpointCard
                  key={ep.id}
                  endpoint={ep}
                  serverName={ep.server_id ? serverNameById[ep.server_id] : undefined}
                  busy={busyId === ep.id}
                  onToggleRun={() => void handleToggleRun(ep)}
                  onEdit={() => {
                    setEditing(ep)
                    setModalOpen(true)
                  }}
                  onDelete={() => setPendingDelete(ep)}
                />
              ))}
            </div>
          )}
        </div>
      </div>

      <AnimatePresence>
        {modalOpen && (
          <TunnelFormModal
            initial={editing}
            servers={servers}
            saving={saving}
            onSave={handleSaveModal}
            onClose={() => {
              setModalOpen(false)
              setEditing(null)
            }}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(pendingDelete)}
        title={t('network.tunnels.delete_title')}
        description={t('network.tunnels.delete_desc', { name: pendingDelete?.name || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={Boolean(pendingDelete && busyId === pendingDelete.id)}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />
    </AppLayout>
  )
}

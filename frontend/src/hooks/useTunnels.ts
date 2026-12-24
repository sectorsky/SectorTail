'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tunnels and the programs that run them: loading, saving, starting, and installing.
 * JA: トンネルと、それを動かすプログラムの読み込み・保存・開始・導入をまとめて扱う。
 */
import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { networkApi, type TunnelBinaryStatus, type TunnelEndpoint, type TunnelEndpointPayload, type TunnelProvider } from '@/lib/api/network'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer } from '@/types'

export function useTunnels() {
  const { t } = useI18n()
  const [tunnels, setTunnels] = useState<TunnelEndpoint[]>([])
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [programs, setPrograms] = useState<TunnelBinaryStatus[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [installing, setInstalling] = useState<TunnelProvider | null>(null)

  const report = useCallback((err: unknown) => {
    if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('common.error'), t))
  }, [t])

  const loadTunnels = useCallback(async () => setTunnels((await networkApi.listTunnels()).data || []), [])
  const loadPrograms = useCallback(async () => setPrograms((await networkApi.listBinaries()).data || []), [])

  useEffect(() => {
    void Promise.all([
      loadTunnels(),
      loadPrograms(),
      serverApi.list().then(({ data }) => setServers(Array.isArray(data) ? data : [])),
    ]).catch(report).finally(() => setLoading(false))
  }, [loadPrograms, loadTunnels, report])

  /** EN: Resolves to whether it was saved. JA: 保存できたかどうかを返す。 */
  const save = async (payload: TunnelEndpointPayload, id?: string): Promise<boolean> => {
    setSaving(true)
    try {
      await (id ? networkApi.updateTunnel(id, payload) : networkApi.createTunnel(payload))
      toast.success(t(id ? 'network.tunnels.updated_msg' : 'network.tunnels.created_msg'))
      await loadTunnels()
      return true
    } catch (err) {
      report(err)
      return false
    } finally {
      setSaving(false)
    }
  }

  const act = async (id: string, action: () => Promise<unknown>, message: string): Promise<boolean> => {
    setBusyId(id)
    try {
      await action()
      toast.success(t(message))
      await loadTunnels()
      return true
    } catch (err) {
      report(err)
      return false
    } finally {
      setBusyId(null)
    }
  }

  const toggle = ({ id, status }: TunnelEndpoint) =>
    status === 'running'
      ? act(id, () => networkApi.stopTunnel(id), 'network.tunnels.stopped_msg')
      : act(id, () => networkApi.startTunnel(id), 'network.tunnels.started_msg')
  const remove = ({ id }: TunnelEndpoint) => act(id, () => networkApi.deleteTunnel(id), 'network.tunnels.deleted_msg')

  const install = async (provider: TunnelProvider) => {
    setInstalling(provider)
    try {
      await networkApi.installBinary(provider)
      toast.success(t('network.tunnels.binary_installed', { provider }))
      await loadPrograms()
    } catch (err) {
      report(err)
    } finally {
      setInstalling(null)
    }
  }

  return { tunnels, servers, programs, loading, busyId, saving, installing, save, toggle, remove, install, refreshPrograms: () => loadPrograms().catch(report) }
}

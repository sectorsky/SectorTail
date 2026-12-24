'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing player lists, server edition awareness, search/auto-refresh, OP levels, and IP bans.
 * JA: プレイヤー一覧、サーバーエディション判定、検索・自動更新、OP レベル変更、および IP BAN 操作を担うカスタムフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import { toastInfo, toastWarning } from '@/components/icons/yumekawaToast'
import { playerApi, serverApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export interface KnownPlayer {
  uuid?: string | null
  name: string
  is_online?: boolean
  last_seen?: string | null
  dimension?: string | null
}

export interface OpEntry {
  name?: string
  uuid?: string
  xuid?: string
  level?: number
  permission?: string
  bypassesPlayerLimit?: boolean
}

export interface BannedIpEntry {
  ip: string
  created?: string
  source?: string
  expires?: string
  reason?: string
}

export type PendingPlayerAction =
  | { kind: 'kick' | 'ban' | 'op' | 'deop' | 'wl_remove' | 'unban'; player: string; opLevel?: number }
  | null

export function usePlayerManagement(
  serverId: string,
  t: (key: string, params?: Record<string, string | number>) => string,
) {
  const [online, setOnline] = useState<string[]>([])
  const [whitelist, setWhitelist] = useState<any[]>([])
  const [banned, setBanned] = useState<any[]>([])
  const [bannedIps, setBannedIps] = useState<BannedIpEntry[]>([])
  const [ipBanSupported, setIpBanSupported] = useState(true)
  const [ops, setOps] = useState<OpEntry[]>([])
  const [historyList, setHistoryList] = useState<KnownPlayer[]>([])
  const [wlConfig, setWlConfig] = useState<{ supported: boolean; enabled: boolean }>({ supported: false, enabled: false })
  const [serverType, setServerType] = useState<string>('vanilla')
  const [wlBusy, setWlBusy] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedPlayer, setSelectedPlayer] = useState<string | null>(null)
  const [pendingAction, setPendingAction] = useState<PendingPlayerAction>(null)
  const [actionBusy, setActionBusy] = useState(false)

  const refreshLists = useCallback(async (forceLive = false) => {
    setRefreshing(true)
    try {
      await Promise.allSettled([
        serverApi.get(serverId).then((r) => setServerType(String(r.data?.server_type || 'vanilla'))),
        playerApi.online(serverId, forceLive).then((r) => setOnline(r.data?.players ?? [])),
        playerApi.whitelist(serverId).then((r) => setWhitelist(r.data?.whitelist ?? [])),
        playerApi.banned(serverId).then((r) => setBanned(r.data?.banned ?? [])),
        playerApi.bannedIps(serverId).then((r) => {
          setIpBanSupported(Boolean(r.data?.supported ?? true))
          setBannedIps(Array.isArray(r.data?.banned_ips) ? r.data.banned_ips : [])
        }),
        playerApi.ops(serverId).then((r) => setOps(Array.isArray(r.data?.ops) ? r.data.ops : [])),
        playerApi.history(serverId).then((r) => setHistoryList(Array.isArray(r.data) ? r.data : [])),
        playerApi.getWhitelistConfig(serverId).then((r) =>
          setWlConfig({ supported: Boolean(r.data?.supported), enabled: Boolean(r.data?.enabled) }),
        ),
      ])
    } finally {
      setRefreshing(false)
      setLoaded(true)
    }
  }, [serverId])

  useEffect(() => {
    void refreshLists()
  }, [refreshLists])

  useEffect(() => {
    if (!autoRefresh) return
    const timer = window.setInterval(() => {
      void refreshLists()
    }, 10000)
    return () => window.clearInterval(timer)
  }, [autoRefresh, refreshLists])

  const act = useCallback(async (fn: () => Promise<any>, msg: string) => {
    try {
      const res = await fn()
      const applied: string | undefined = res?.data?.applied
      if (applied === 'offline') toastInfo(t('players.applied_offline'))
      else if (applied === 'offline_partial') toastWarning(t('players.applied_offline_partial'))
      else if (applied === 'restart_required') toastWarning(t('players.applied_restart_required'))
      else if (applied === 'skipped') toastInfo(t('players.applied_skipped'))
      else toast.success(msg)
      if (res?.data?.requires_reload) {
        toastWarning(t('players.op_level_reload_hint'))
      }
      await refreshLists()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('players.error'), t))
    }
  }, [refreshLists, t])

  const handleWhitelistToggle = async (nextEnabled: boolean) => {
    setWlBusy(true)
    try {
      await act(
        () => playerApi.setWhitelistConfig(serverId, nextEnabled),
        nextEnabled ? t('players.whitelist_turned_on') : t('players.whitelist_turned_off'),
      )
    } finally {
      setWlBusy(false)
    }
  }

  const executePendingAction = async (reason?: string) => {
    if (!pendingAction) return
    setActionBusy(true)
    const { kind, player, opLevel } = pendingAction
    try {
      if (kind === 'kick') await act(() => playerApi.kick(serverId, player, reason || ''), t('players.kicked', { name: player }))
      else if (kind === 'ban') await act(() => playerApi.ban(serverId, player, reason || ''), t('players.banned_player', { name: player }))
      else if (kind === 'op') await act(() => playerApi.op(serverId, player, opLevel), t('players.opped', { name: player }))
      else if (kind === 'deop') await act(() => playerApi.deop(serverId, player), t('players.deopped', { name: player }))
      else if (kind === 'wl_remove') await act(() => playerApi.whitelistRemove(serverId, player), t('players.removed_player'))
      else if (kind === 'unban') await act(() => playerApi.unban(serverId, player), t('players.unbanned'))
      setPendingAction(null)
    } finally {
      setActionBusy(false)
    }
  }

  const isBedrock = serverType.toLowerCase() === 'bedrock'
  const q = searchQuery.trim().toLowerCase()

  const onlineNameSet = useMemo(() => new Set(online.map((n) => n.toLowerCase())), [online])
  const whitelistNameSet = useMemo(() => new Set(whitelist.map((entry) => String(entry.name || '').toLowerCase())), [whitelist])
  const opNameSet = useMemo(() => new Set(ops.map((e) => (e.name || '').toLowerCase()).filter(Boolean)), [ops])
  const filteredOnline = useMemo(() => (q ? online.filter((p) => p.toLowerCase().includes(q)) : online), [online, q])
  const offlineList = useMemo(
    () =>
      historyList.filter((p) => {
        if (p.is_online || (p.name && onlineNameSet.has(p.name.toLowerCase()))) return false
        if (!q) return true
        return (p.name || '').toLowerCase().includes(q) || (p.uuid || '').toLowerCase().includes(q)
      }),
    [historyList, onlineNameSet, q],
  )
  const filteredWhitelist = useMemo(() => (q ? whitelist.filter((p) => (p.name || '').toLowerCase().includes(q)) : whitelist), [q, whitelist])
  const filteredOps = useMemo(() => (q ? ops.filter((p) => (p.name || p.xuid || p.uuid || '').toLowerCase().includes(q)) : ops), [ops, q])
  const filteredBanned = useMemo(() => (q ? banned.filter((p) => (p.name || '').toLowerCase().includes(q) || (p.reason || '').toLowerCase().includes(q)) : banned), [banned, q])
  const filteredBannedIps = useMemo(() => (q ? bannedIps.filter((e) => e.ip.toLowerCase().includes(q) || (e.reason || '').toLowerCase().includes(q)) : bannedIps), [bannedIps, q])

  return {
    online,
    filteredOnline,
    offlineList,
    historyList,
    filteredWhitelist,
    whitelistCount: whitelist.length,
    filteredOps,
    opsCount: ops.length,
    filteredBanned,
    bannedCount: banned.length,
    filteredBannedIps,
    ipBanSupported,
    opNameSet,
    whitelistNameSet,
    wlConfig,
    isBedrock,
    wlBusy,
    refreshing,
    loaded,
    autoRefresh,
    setAutoRefresh,
    searchQuery,
    setSearchQuery,
    selectedPlayer,
    setSelectedPlayer,
    pendingAction,
    setPendingAction,
    actionBusy,
    refreshLists,
    act,
    handleWhitelistToggle,
    executePendingAction,
    updateOpLevel: (name: string, level: number) =>
      act(() => playerApi.updateOpLevel(serverId, name, level), t('players.op_level_updated_toast', { name, level })),
    banIp: (ip: string, reason: string) =>
      act(() => playerApi.banIp(serverId, ip, reason), t('players.ip_banned_toast', { ip })),
    unbanIp: (ip: string) =>
      act(() => playerApi.unbanIp(serverId, ip), t('players.ip_unbanned_toast', { ip })),
  }
}

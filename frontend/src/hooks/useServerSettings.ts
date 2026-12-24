// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook orchestrating server settings state, URL tab routing, per-tab dirty tracking, and saves.
 * JA: サーバー個別設定の状態管理、URLタブ同期、タブ別未保存検知、および個別保存を統括するカスタムフック。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { usePathname, useRouter, useSearchParams } from 'next/navigation'
import toast from 'react-hot-toast'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useServerRuntimePreview } from '@/hooks/useServerRuntimePreview'
import { discordApi, serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { isReauthCancelled } from '@/lib/reauth'
import {
  computeDirtyMap,
  createInitialServerSettingsForm,
  mergeTabFromServer,
  parseServerSettingsTab,
  resetTabToBaseline,
  SaveableTabId,
  ServerSettingsDirtyMap,
  ServerSettingsForm,
  ServerSettingsTabId,
} from '@/lib/serverSettings'
import { buildPayloadForTab, findConflictingPortServerNames } from '@/lib/serverSettingsPayloads'
import { notifyServerIconChanged, refreshServerList } from '@/lib/serverListStore'
import { extractErrorMessage } from '@/lib/utils'
import { MinecraftServer } from '@/types'

export function useServerSettings(serverId: string) {
  const { t } = useI18n()
  const tRef = useRef(t)
  useEffect(() => {
    tRef.current = t
  }, [t])

  const router = useRouter()
  const pathname = usePathname()
  const searchParams = useSearchParams()

  const { hasPermission, hasServerPermission } = useAuth()
  const canUpdateServer = hasServerPermission(PERM.SERVER_UPDATE, serverId)
  const canWriteSettings = hasServerPermission(PERM.SERVER_SETTINGS_WRITE, serverId)
  const canManageDiscord = hasServerPermission(PERM.DISCORD_MANAGE, serverId)
  const canCloneServer =
    hasPermission(PERM.SERVER_CREATE) && hasServerPermission(PERM.SERVER_READ, serverId)
  const canDeleteServer = hasServerPermission(PERM.SERVER_DELETE, serverId)

  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [allServers, setAllServers] = useState<MinecraftServer[]>([])
  const [loading, setLoading] = useState(true)
  const [savingTab, setSavingTab] = useState<SaveableTabId | null>(null)
  const [form, setForm] = useState<ServerSettingsForm | null>(null)
  const [savedForm, setSavedForm] = useState<ServerSettingsForm | null>(null)
  const [propertiesDirty, setPropertiesDirty] = useState(false)
  const [hasCustomIcon, setHasCustomIcon] = useState(false)
  const [rconPasswordSet, setRconPasswordSet] = useState(false)
  const [rconRegenerating, setRconRegenerating] = useState(false)
  const [webhookTesting, setWebhookTesting] = useState(false)

  const activeTab = useMemo(() => parseServerSettingsTab(searchParams.get('tab')), [searchParams])

  const setActiveTab = useCallback(
    (nextTab: ServerSettingsTabId) => {
      const nextParams = new URLSearchParams(searchParams.toString())
      if (nextTab === 'general') {
        nextParams.delete('tab')
      } else {
        nextParams.set('tab', nextTab)
      }
      const query = nextParams.toString()
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false })
    },
    [pathname, router, searchParams],
  )

  const syncServerResponse = useCallback(
    (freshServer: MinecraftServer, preserveDirtyTabs: boolean) => {
      const ext = freshServer as MinecraftServer & { rcon_password_set?: boolean }
      setServer(freshServer)
      setHasCustomIcon(Boolean(freshServer.has_custom_icon))
      setRconPasswordSet(Boolean(ext.rcon_password_set))
      setAllServers((prev) =>
        prev.some((s) => s.id === freshServer.id)
          ? prev.map((s) => (s.id === freshServer.id ? freshServer : s))
          : prev,
      )
      const freshBaseline = createInitialServerSettingsForm(freshServer)
      if (!preserveDirtyTabs) {
        setForm(freshBaseline)
        setSavedForm(freshBaseline)
        return
      }
      setSavedForm((prevSaved) => {
        setForm((prevForm) => {
          if (!prevForm || !prevSaved) return freshBaseline
          const dirtyNow = computeDirtyMap(prevForm, prevSaved, false)
          let merged = prevForm
          for (const tabId of ['general', 'runtime', 'integrations', 'maintenance'] as const) {
            if (!dirtyNow[tabId]) merged = mergeTabFromServer(merged, freshServer, tabId)
          }
          return merged
        })
        return freshBaseline
      })
    },
    [],
  )

  const loadInitial = useCallback(async () => {
    setLoading(true)
    try {
      const res = await serverApi.get(serverId)
      syncServerResponse(res.data as MinecraftServer, false)
      serverApi
        .list()
        .then((listRes) => setAllServers(Array.isArray(listRes.data) ? listRes.data : []))
        .catch(() => setAllServers([]))
    } catch {
      toast.error(tRef.current('server_settings.fetch_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, syncServerResponse])

  const reloadAfterExternalAction = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      syncServerResponse(res.data as MinecraftServer, true)
    } catch {
      toast.error(tRef.current('server_settings.fetch_error'))
    }
  }, [serverId, syncServerResponse])

  useEffect(() => {
    void loadInitial()
  }, [loadInitial])

  const dirtyMap: ServerSettingsDirtyMap = useMemo(
    () => computeDirtyMap(form, savedForm, propertiesDirty),
    [form, savedForm, propertiesDirty],
  )
  const hasAnyUnsaved = useMemo(() => Object.values(dirtyMap).some(Boolean), [dirtyMap])

  useEffect(() => {
    if (!hasAnyUnsaved) return
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)
    return () => window.removeEventListener('beforeunload', handleBeforeUnload)
  }, [hasAnyUnsaved])

  const updateForm = useCallback((patch: Partial<ServerSettingsForm>) => {
    setForm((prev) => (prev ? { ...prev, ...patch } : prev))
  }, [])

  const saveTab = useCallback(
    async (tabId: SaveableTabId) => {
      if (!server || !form || !savedForm || savingTab) return
      const result = buildPayloadForTab(tabId, form, savedForm, server)
      if (result.errorKey) {
        toast.error(tRef.current(result.errorKey, result.errorParams))
        return
      }
      if (!result.payload) return

      setSavingTab(tabId)
      try {
        const res = await serverApi.update(serverId, result.payload)
        const updated = res.data as MinecraftServer
        const freshBaseline = createInitialServerSettingsForm(updated)
        setServer(updated)
        void refreshServerList({ force: true })
        setAllServers((prev) =>
          prev.some((s) => s.id === updated.id)
            ? prev.map((s) => (s.id === updated.id ? updated : s))
            : prev,
        )
        setSavedForm(freshBaseline)
        // EN: Sync only the saved tab in form state so unsaved edits in other tabs remain intact.
        // JA: 保存したタブの項目のみを form に反映し、他タブで編集中の未保存入力を維持する。
        setForm((prev) => (prev ? mergeTabFromServer(prev, updated, tabId) : freshBaseline))
        toast.success(tRef.current('server_settings.save_success'))
        if (result.warnRconRestart) toast(tRef.current('servers.settings.rcon_restart_note'))
      } catch (e) {
        toast.error(extractErrorMessage(e, tRef.current('server_settings.save_error'), tRef.current))
      } finally {
        setSavingTab(null)
      }
    },
    [form, savedForm, savingTab, server, serverId],
  )

  const discardTab = useCallback(
    (tabId: SaveableTabId) => {
      if (!savedForm) return
      setForm((prev) => (prev ? resetTabToBaseline(prev, savedForm, tabId) : prev))
      toast.success(tRef.current('server_settings.discard_done'))
    },
    [savedForm],
  )

  const regenerateRcon = useCallback(async () => {
    if (rconRegenerating) return
    setRconRegenerating(true)
    try {
      await serverApi.regenerateRcon(serverId)
      toast.success(tRef.current('api.servers.rcon_regenerated'))
      setRconPasswordSet(true)
    } catch (e) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, tRef.current('server_settings.save_error'), tRef.current))
    } finally {
      setRconRegenerating(false)
    }
  }, [rconRegenerating, serverId])

  const testWebhook = useCallback(async () => {
    const trimmed = (form?.discord_webhook_url || '').trim()
    if (!trimmed || webhookTesting) return
    setWebhookTesting(true)
    try {
      await discordApi.webhookTest(serverId, trimmed)
      toast.success(tRef.current('server_settings.webhook_test_success'))
    } catch {
      toast.error(tRef.current('server_settings.webhook_test_error'))
    } finally {
      setWebhookTesting(false)
    }
  }, [form?.discord_webhook_url, serverId, webhookTesting])

  const handleIconChanged = useCallback((hasCustom: boolean) => {
    setHasCustomIcon(hasCustom)
    notifyServerIconChanged(serverId)
    void refreshServerList({ force: true })
    setServer((prev) => (prev ? { ...prev, has_custom_icon: hasCustom } : prev))
  }, [serverId])

  const savedServerType = (server?.server_type || 'vanilla').toLowerCase()
  const effectiveServerType = (form?.server_type || savedServerType).toLowerCase()
  const runtimePreview = useServerRuntimePreview(server, serverId, form, effectiveServerType)

  const conflictingPortServerNames = useMemo(
    () =>
      findConflictingPortServerNames(allServers, serverId, form?.port || '', savedServerType),
    [allServers, savedServerType, form?.port, serverId],
  )

  return {
    server,
    form,
    loading,
    savingTab,
    activeTab,
    dirtyMap,
    ...runtimePreview,
    conflictingPortServerNames,
    hasCustomIcon,
    rconPasswordSet,
    rconRegenerating,
    webhookTesting,
    savedServerType,
    effectiveServerType,
    canUpdateServer,
    canWriteSettings,
    canManageDiscord,
    canCloneServer,
    canDeleteServer,
    setActiveTab,
    updateForm,
    saveTab,
    discardTab,
    setPropertiesDirty,
    regenerateRcon,
    testWebhook,
    handleIconChanged,
    reloadAfterExternalAction,
  }
}

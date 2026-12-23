// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing Discord credential sets CRUD, inheritance, toggle, and deletion confirmation state.
 * JA: Discord 資格情報セットの一覧取得、作成・編集、継承、有効切替、および削除確認状態を管理するカスタムフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { discordCredentialsApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { DISCORD_SNOWFLAKE_RE, formatAutomationTaskMessage } from '@/lib/automation'
import { extractErrorMessage } from '@/lib/utils'
import type { DiscordCredentialSetSafe } from '@/lib/automation/taskTypes'

export function useDiscordCredentials(
  scope: 'global' | 'server',
  serverId?: string | null,
  onMutated?: () => void,
) {
  const { t } = useI18n()
  const { hasPermission, hasServerPermission } = useAuth()
  const canWrite =
    scope === 'global'
      ? hasPermission(PERM.MENU_SETTINGS_WRITE)
      : serverId
        ? hasServerPermission(PERM.DISCORD_MANAGE, serverId)
        : false

  const [kindTab, setKindTab] = useState<'webhook' | 'bot'>('webhook')
  const [items, setItems] = useState<DiscordCredentialSetSafe[]>([])
  const [globalSources, setGlobalSources] = useState<DiscordCredentialSetSafe[]>([])
  const [loading, setLoading] = useState(true)
  const [showEditor, setShowEditor] = useState(false)
  const [editing, setEditing] = useState<DiscordCredentialSetSafe | null>(null)
  const [showInherit, setShowInherit] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<DiscordCredentialSetSafe | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [testTarget, setTestTarget] = useState<DiscordCredentialSetSafe | null>(null)
  const [testingId, setTestingId] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      if (scope === 'global') {
        const res = await discordCredentialsApi.listGlobal()
        setItems((res.data as DiscordCredentialSetSafe[]) || [])
      } else if (serverId) {
        const res = await discordCredentialsApi.listServer(serverId)
        setItems((res.data as DiscordCredentialSetSafe[]) || [])
        try {
          const gres = await discordCredentialsApi.listGlobal()
          setGlobalSources((gres.data as DiscordCredentialSetSafe[]) || [])
        } catch {
          setGlobalSources([])
        }
      }
    } catch {
      toast.error(t('discord_cred.load_error'))
    } finally {
      setLoading(false)
    }
  }, [scope, serverId, t])

  useEffect(() => {
    void load()
  }, [load])

  const openCreate = () => {
    setEditing(null)
    setShowEditor(true)
  }

  const openEdit = (cred: DiscordCredentialSetSafe) => {
    setEditing(cred)
    setShowEditor(true)
  }

  const handleSubmit = async (payload: {
    name: string
    kind: 'webhook' | 'bot'
    scope: 'global' | 'server'
    server_id?: string | null
    secret_value: string
    default_channel_id: string
    description: string
    is_enabled: boolean
  }) => {
    try {
      if (editing) {
        const updateBody: Record<string, unknown> = {
          name: payload.name,
          description: payload.description,
          default_channel_id: payload.default_channel_id,
          is_enabled: payload.is_enabled,
        }
        if (payload.secret_value && payload.secret_value.trim()) {
          updateBody.secret_value = payload.secret_value
        }
        if (scope === 'global') {
          await discordCredentialsApi.updateGlobal(editing.id, updateBody)
        } else if (serverId) {
          await discordCredentialsApi.updateServer(serverId, editing.id, updateBody)
        }
        toast.success(t('discord_cred.updated'))
      } else {
        if (scope === 'global') {
          await discordCredentialsApi.createGlobal({ ...payload, scope: 'global', server_id: null })
        } else if (serverId) {
          await discordCredentialsApi.createServer(serverId, { ...payload, scope: 'server', server_id: serverId })
        }
        toast.success(t('discord_cred.created'))
      }
      setShowEditor(false)
      onMutated?.()
      void load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
      throw e
    }
  }

  const handleInheritSubmit = async (payload: {
    source_id: string
    new_name: string
    new_secret_value: string
    default_channel_id: string
    description: string
    scope: 'global' | 'server'
    server_id?: string | null
    is_enabled: boolean
  }) => {
    try {
      const body = {
        new_name: payload.new_name,
        new_secret_value: payload.new_secret_value,
        default_channel_id: payload.default_channel_id,
        description: payload.description,
        scope: payload.scope,
        server_id: payload.server_id,
        is_enabled: payload.is_enabled,
      }
      if (scope === 'global') {
        await discordCredentialsApi.inheritGlobal(payload.source_id, body)
      } else if (serverId) {
        await discordCredentialsApi.inheritServer(serverId, payload.source_id, body)
      }
      toast.success(t('discord_cred.inherited'))
      setShowInherit(false)
      onMutated?.()
      void load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
      throw e
    }
  }

  const confirmDelete = async () => {
    if (!deleteTarget || deleting) return
    setDeleting(true)
    try {
      if (scope === 'global') {
        await discordCredentialsApi.deleteGlobal(deleteTarget.id)
      } else if (serverId) {
        await discordCredentialsApi.deleteServer(serverId, deleteTarget.id)
      }
      toast.success(t('discord_cred.deleted'))
      setDeleteTarget(null)
      onMutated?.()
      void load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    } finally {
      setDeleting(false)
    }
  }

  const toggleEnabled = async (cred: DiscordCredentialSetSafe) => {
    try {
      const body = { is_enabled: !cred.is_enabled }
      if (scope === 'global') {
        await discordCredentialsApi.updateGlobal(cred.id, body)
      } else if (serverId) {
        await discordCredentialsApi.updateServer(serverId, cred.id, body)
      }
      onMutated?.()
      void load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('common.error'), t))
    }
  }

  const executeTest = async (cred: DiscordCredentialSetSafe, channelIdOverride?: string) => {
    if (testingId) return
    const cleanCh = (channelIdOverride || '').trim()
    if (cred.kind === 'bot') {
      if (cleanCh && !DISCORD_SNOWFLAKE_RE.test(cleanCh)) {
        toast.error(t('discord_cred.error.invalid_channel_id'))
        return
      }
      if (!cleanCh && !cred.has_default_channel_id) {
        setTestTarget(cred)
        return
      }
    }
    setTestingId(cred.id)
    try {
      const payload = cleanCh ? { channel_id: cleanCh } : {}
      const res =
        scope === 'global'
          ? await discordCredentialsApi.testGlobal(cred.id, payload)
          : serverId
            ? await discordCredentialsApi.testServer(serverId, cred.id, payload)
            : null
      const data = res?.data
      if (data?.ok) {
        toast.success(t('discord_cred.test_success'))
        setTestTarget(null)
      } else {
        const detail = formatAutomationTaskMessage(t, data?.message, data || null)
        toast.error(t('discord_cred.test_failed', { detail: detail || t('common.error') }))
      }
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('discord_cred.test_failed', { detail: t('common.error') }), t))
    } finally {
      setTestingId(null)
    }
  }

  return {
    canWrite,
    kindTab,
    setKindTab,
    items,
    filtered: items.filter((c) => c.kind === kindTab),
    inheritSources: scope === 'server' ? [...items, ...globalSources] : items,
    loading,
    showEditor,
    setShowEditor,
    editing,
    showInherit,
    setShowInherit,
    deleteTarget,
    setDeleteTarget,
    deleting,
    testTarget,
    setTestTarget,
    testingId,
    openCreate,
    openEdit,
    handleSubmit,
    handleInheritSubmit,
    confirmDelete,
    toggleEnabled,
    executeTest,
  }
}

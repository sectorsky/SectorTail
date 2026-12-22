// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server creation form state, presets, host info, Java sync, and submission.
 * JA: サーバー新規作成モーダルの入力状態、プリセット適用、ホスト情報取得、Java 自動追従、および送信処理を担うフック。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'

import {
  type CreateServerPreset,
  parseJvmMemoryMb,
  requiresExplicitEula,
} from '@/components/server/createServerPresets'
import { useCreateServerVersions } from '@/components/server/useCreateServerVersions'
import { useI18n } from '@/contexts/I18nContext'
import { serverApi } from '@/lib/api'
import { buildCreateServerPayload, type CreateServerFormState } from '@/lib/createServerPayload'
import { refreshNotificationsNow } from '@/lib/notificationStore'
import { getRecommendedJava, isProxyServerType } from '@/lib/serverTypes'
import { extractErrorMessage } from '@/lib/utils'
import type { MinecraftServer, ServerType } from '@/types'

export function useCreateServerForm(onClose: () => void, onCreated: () => void) {
  const { t } = useI18n()
  const [form, setForm] = useState<CreateServerFormState>(() => ({
    name: '',
    display_name: '',
    server_type: 'vanilla',
    mc_version: '',
    java_version: String(getRecommendedJava('', 'vanilla')),
    max_memory: '2G',
    min_memory: '1G',
    port: '',
    port_secondary: '',
    motd: t('servers.default_motd'),
    auto_start_on_boot: false,
    auto_restart_on_crash: false,
    auto_restart: false,
    level_seed: '',
    eula_accepted: false,
    jvm_args: '',
    jar_file: '',
    launch_file: '',
    rcon_enabled: false,
    rcon_port: '',
    max_crash_restarts: '3',
    crash_restart_delay_sec: '10',
    memory_max_mb: '',
    cpu_quota_percent: '',
    metrics_retention_days: '',
    maintenance_mode: false,
    dynmap_url: '',
    discord_webhook_url: '',
    discord_auto_start_mode: 'backend_boot',
    discord_chat_relay_enabled: true,
    discord_allowed_role_ids: '',
    discord_channel_id: '',
    discord_bot_token: '',
    discord_bot_token_mode: 'direct',
    discord_bot_credential_id: '',
  }))
  const [activePresetId, setActivePresetId] = useState<CreateServerPreset['id'] | null>(null)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [javaManuallySelected, setJavaManuallySelected] = useState(false)
  const [loading, setLoading] = useState(false)
  const [systemInfo, setSystemInfo] = useState<{
    os?: string
    is_termux?: boolean
    memory_total_mb?: number
  } | null>(null)
  const [existingServers, setExistingServers] = useState<MinecraftServer[]>([])

  const setMcVersion = useCallback((nextVer: string) => setForm((f) => ({ ...f, mc_version: nextVer })), [])
  const verState = useCreateServerVersions(form.server_type, form.mc_version, setMcVersion)
  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'
  const hostMemoryTotalMb =
    typeof systemInfo?.memory_total_mb === 'number' && Number.isFinite(systemInfo.memory_total_mb)
      ? systemInfo.memory_total_mb
      : null
  const isBedrock = form.server_type === 'bedrock'
  const isProxy = isProxyServerType(form.server_type)
  const needsEula = requiresExplicitEula(form.server_type)

  const minMb = parseJvmMemoryMb(form.min_memory)
  const maxMb = parseJvmMemoryMb(form.max_memory)
  const memoryRangeInvalid = !isBedrock && minMb !== null && maxMb !== null && minMb > maxMb

  const effectiveMcVersion =
    form.server_type === 'neoforge' ? verState.neoforgeMcVersion || form.mc_version : form.mc_version
  const recommendedJava = useMemo(
    () => getRecommendedJava(effectiveMcVersion, form.server_type),
    [effectiveMcVersion, form.server_type],
  )

  useEffect(() => {
    if (isBedrock || javaManuallySelected) return
    const nextJava = String(recommendedJava)
    setForm((curr) => (curr.java_version === nextJava ? curr : { ...curr, java_version: nextJava }))
  }, [isBedrock, javaManuallySelected, recommendedJava])

  useEffect(() => {
    let cancelled = false
    serverApi.systemInfo()
      .then((res) => { if (!cancelled) setSystemInfo(res.data) })
      .catch(() => { if (!cancelled) setSystemInfo(null) })
    serverApi.list()
      .then((res) => { if (!cancelled) setExistingServers(Array.isArray(res.data) ? res.data : []) })
      .catch(() => { if (!cancelled) setExistingServers([]) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (isTermux && form.server_type === 'bedrock') {
      setForm((curr) => ({ ...curr, server_type: 'vanilla' }))
      toast.error(t('servers.bedrock_not_on_termux'))
    }
  }, [isTermux, form.server_type, t])

  const handleServerTypeChange = (nextType: ServerType) => {
    if (nextType === 'bedrock' && isTermux) {
      toast.error(t('servers.bedrock_not_on_termux'))
      return
    }
    setActivePresetId(null)
    const defaultVer = verState.getDefaultVersionForType(nextType)
    const nextRecJava = String(getRecommendedJava(defaultVer, nextType))
    setForm((f) => ({
      ...f,
      server_type: nextType,
      mc_version: defaultVer,
      java_version: javaManuallySelected ? f.java_version : nextRecJava,
    }))
  }

  const handleSelectPreset = (preset: CreateServerPreset) => {
    if (preset.serverType === 'bedrock' && isTermux) {
      toast.error(t('servers.bedrock_not_on_termux'))
      return
    }
    const defaultVer = verState.getDefaultVersionForType(preset.serverType)
    const nextRecJava = String(getRecommendedJava(defaultVer, preset.serverType))
    setActivePresetId(preset.id)
    setJavaManuallySelected(false)
    setForm((f) => ({
      ...f,
      server_type: preset.serverType,
      mc_version: defaultVer,
      min_memory: preset.minMemory,
      max_memory: preset.maxMemory,
      port: preset.port ?? '',
      java_version: nextRecJava,
    }))
  }

  const handleJavaVersionChange = (nextJava: string) => {
    setJavaManuallySelected(true)
    setForm((f) => ({ ...f, java_version: nextJava }))
  }

  const handleResetJavaAuto = () => {
    setJavaManuallySelected(false)
    setForm((f) => ({ ...f, java_version: String(recommendedJava) }))
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (loading) return
    if (memoryRangeInvalid) {
      toast.error(t('servers.memory_min_gt_max_error'))
      return
    }
    if (needsEula && !form.eula_accepted) {
      toast.error(t('servers.eula_required_error'))
      return
    }
    setLoading(true)
    try {
      if (isTermux && form.server_type === 'bedrock') {
        toast.error(t('servers.bedrock_not_on_termux'))
        return
      }
      if (form.server_type === 'neoforge' && !verState.neoforgeVersion) {
        toast.error(t('servers.neoforge_version_required'))
        return
      }
      await serverApi.create(buildCreateServerPayload(form, verState))
      toast.success(t('servers.create_success'))
      window.dispatchEvent(new CustomEvent('task-started'))
      refreshNotificationsNow()
      onCreated()
      onClose()
    } catch (err: unknown) {
      const detail = extractErrorMessage(err, t('common.error'), t)
      toast.error(detail)
      if (isBedrock && !verState.bedrockManualUrl.trim()) {
        const lower = detail.toLowerCase()
        if (lower.includes('bedrock') || lower.includes('could not') || lower.includes('version')) {
          verState.setBedrockFetchFailed(true)
          verState.setShowBedrockManual(true)
        }
      }
    } finally {
      setLoading(false)
    }
  }

  return {
    form,
    setForm,
    setMcVersion,
    activePresetId,
    setActivePresetId,
    showAdvanced,
    setShowAdvanced,
    javaManuallySelected,
    loading,
    isTermux,
    hostMemoryTotalMb,
    isBedrock,
    isProxy,
    needsEula,
    memoryRangeInvalid,
    recommendedJava,
    existingServers,
    verState,
    handleServerTypeChange,
    handleSelectPreset,
    handleJavaVersionChange,
    handleResetJavaAuto,
    submit,
  }
}

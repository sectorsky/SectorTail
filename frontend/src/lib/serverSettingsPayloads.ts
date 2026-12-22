// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure per-tab validation rules, partial PATCH payload builders, and derived option helpers for server settings.
 * JA: サーバー個別設定のタブ別入力検証、部分PATCHペイロード構築、および選択肢生成ヘルパー。
 */

import {
  encodeMotdForProperties,
  normalizeBedrockServerName,
  validateBedrockServerName,
} from '@/lib/motd'
import { isSafeHttpUrl, SaveableTabId, ServerSettingsForm } from '@/lib/serverSettings'
import { isProxyServerType, SUPPORTED_JAVA_LTS_VERSIONS } from '@/lib/serverTypes'
import { JavaRuntime, MinecraftServer } from '@/types'

export interface TabPayloadResult {
  payload?: Record<string, unknown>
  errorKey?: string
  errorParams?: Record<string, string | number>
  warnRconRestart?: boolean
}

export function buildGeneralTabPayload(
  form: ServerSettingsForm,
  server: MinecraftServer,
): TabPayloadResult {
  const displayName = form.display_name.trim()
  if (!displayName) {
    return { errorKey: 'server_settings.display_name_invalid' }
  }

  const savedType = (server.server_type || 'vanilla').toLowerCase()
  const isBedrock = savedType === 'bedrock'
  const isProxy = isProxyServerType(savedType)

  const payload: Record<string, unknown> = {
    display_name: displayName,
  }

  const portStr = String(form.port || '').trim()
  const newPort = Number(portStr)
  if (!portStr || !Number.isInteger(newPort) || newPort < 1 || newPort > 65535) {
    return { errorKey: 'server_settings.port_invalid' }
  }
  payload.port = newPort

  if (!isProxy) {
    const secStr = String(form.port_secondary || '').trim()
    if (!secStr) {
      payload.port_secondary = null
    } else {
      const secNum = Number(secStr)
      if (!Number.isInteger(secNum) || secNum < 1 || secNum > 65535) {
        return { errorKey: 'server_settings.port_invalid' }
      }
      payload.port_secondary = secNum
    }
  }

  if (isBedrock) {
    const nameErr = validateBedrockServerName(form.motd)
    if (nameErr) return { errorKey: nameErr }
    payload.motd = normalizeBedrockServerName(form.motd)
  } else if (!isProxy) {
    payload.motd = encodeMotdForProperties(form.motd, savedType, server.mc_version)
  }

  return { payload }
}

export function buildRuntimeTabPayload(
  form: ServerSettingsForm,
  savedServerType: string,
): TabPayloadResult {
  const effectiveType = savedServerType.toLowerCase()
  const isBedrock = effectiveType === 'bedrock'
  const isModded = effectiveType === 'forge' || effectiveType === 'neoforge'

  const payload: Record<string, unknown> = {
    auto_start_on_boot: Boolean(form.auto_start_on_boot),
    auto_restart_on_crash: Boolean(form.auto_restart_on_crash),
    max_crash_restarts: Number(form.max_crash_restarts) || 3,
    crash_restart_delay_sec: Number(form.crash_restart_delay_sec) || 10,
  }

  if (!isModded) {
    const lf = String(form.launch_file || '').trim()
    if (lf && (lf !== lf.replace(/\\/g, '/').split('/').pop() || lf === '.' || lf === '..')) {
      return { errorKey: 'server_settings.launch_file_invalid' }
    }
    payload.launch_file = lf
  }

  if (isBedrock) {
    payload.java_version = null
  } else {
    payload.max_memory = form.max_memory.trim()
    payload.min_memory = form.min_memory.trim()
    payload.jvm_args = form.jvm_args
    payload.java_version = form.java_version ? form.java_version.trim() : null
  }

  const memRaw = String(form.memory_max_mb || '').trim()
  if (!memRaw || memRaw === '0') {
    payload.memory_max_mb = null
  } else {
    if (!/^\d+$/.test(memRaw)) return { errorKey: 'resource_limits.mem_invalid' }
    const memVal = Number(memRaw)
    if (!Number.isInteger(memVal) || memVal < 128 || memVal > 1048576) {
      return { errorKey: 'resource_limits.mem_invalid' }
    }
    payload.memory_max_mb = memVal
  }

  const cpuRaw = String(form.cpu_quota_percent || '').trim()
  if (!cpuRaw || cpuRaw === '0') {
    payload.cpu_quota_percent = null
  } else {
    if (!/^\d+$/.test(cpuRaw)) return { errorKey: 'resource_limits.cpu_invalid' }
    const cpuVal = Number(cpuRaw)
    if (!Number.isInteger(cpuVal) || cpuVal < 10 || cpuVal > 1600) {
      return { errorKey: 'resource_limits.cpu_invalid' }
    }
    payload.cpu_quota_percent = cpuVal
  }

  return { payload }
}

export function buildIntegrationsTabPayload(
  form: ServerSettingsForm,
  savedForm: ServerSettingsForm,
  savedServerType: string,
): TabPayloadResult {
  const effectiveType = savedServerType.toLowerCase()
  const isBedrock = effectiveType === 'bedrock'
  const isProxy = isProxyServerType(effectiveType)

  const dynmap = form.dynmap_url.trim()
  if (dynmap && !isSafeHttpUrl(dynmap)) {
    return { errorKey: 'server_settings.dynmap_url_invalid' }
  }

  const webhookUrlTrimmed = form.discord_webhook_url.trim()
  if (webhookUrlTrimmed && !isSafeHttpUrl(webhookUrlTrimmed)) {
    return { errorKey: 'api.settings.invalid_webhook_url' }
  }

  const payload: Record<string, unknown> = {
    dynmap_url: dynmap,
    discord_channel_id: form.discord_channel_id.trim(),
    discord_webhook_url: webhookUrlTrimmed,
    discord_auto_start_mode: form.discord_auto_start_mode,
    discord_chat_relay_enabled: Boolean(form.discord_chat_relay_enabled),
    discord_allowed_role_ids: form.discord_allowed_role_ids.trim(),
    discord_config: form.discord_config,
  }

  if (form.discord_bot_token_mode === 'credential') {
    const credId = form.discord_bot_credential_id.trim()
    if (!credId) {
      return { errorKey: 'server_settings.discord_bot_cred_required' }
    }
    payload.discord_bot_credential_id = credId
  } else {
    payload.discord_bot_credential_id = null
    if (form.clear_discord_bot_token) {
      payload.clear_discord_bot_token = true
    } else if (form.discord_bot_token.trim()) {
      payload.discord_bot_token = form.discord_bot_token.trim()
    }
  }

  let warnRconRestart = false
  if (!isBedrock && !isProxy) {
    payload.rcon_enabled = Boolean(form.rcon_enabled)
    const rconPortStr = String(form.rcon_port || '').trim()
    if (!rconPortStr) {
      payload.rcon_port = null
    } else {
      const rp = Number(rconPortStr)
      if (!Number.isInteger(rp) || rp < 1 || rp > 65535) {
        return { errorKey: 'server_settings.port_invalid' }
      }
      const primaryPort = Number(savedForm.port)
      const secPort = savedForm.port_secondary ? Number(savedForm.port_secondary) : null
      if (rp === primaryPort || (secPort !== null && rp === secPort)) {
        return { errorKey: 'api.servers.rcon_port_in_use', errorParams: { port: rp } }
      }
      payload.rcon_port = rp
    }
    warnRconRestart =
      form.rcon_enabled !== savedForm.rcon_enabled ||
      form.rcon_port.trim() !== savedForm.rcon_port.trim()
  }

  return { payload, warnRconRestart }
}

export function buildMaintenanceTabPayload(
  form: ServerSettingsForm,
  server: MinecraftServer,
): TabPayloadResult {
  const serverType = (form.server_type || server.server_type || 'vanilla').toLowerCase()
  const maintenanceMode = Boolean(form.maintenance_mode)
  const raw = String(form.metrics_retention_days || '').trim()
  if (!raw) {
    return {
      payload: {
        server_type: serverType,
        metrics_retention_days: null,
        maintenance_mode: maintenanceMode,
      },
    }
  }
  if (!/^\d+$/.test(raw)) {
    return { errorKey: 'server_settings.metrics_retention_invalid' }
  }
  const days = Number(raw)
  if (!Number.isInteger(days) || days < 0 || days > 3650) {
    return { errorKey: 'server_settings.metrics_retention_invalid' }
  }
  return {
    payload: {
      server_type: serverType,
      metrics_retention_days: days,
      maintenance_mode: maintenanceMode,
    },
  }
}

export function buildPayloadForTab(
  tabId: SaveableTabId,
  form: ServerSettingsForm,
  savedForm: ServerSettingsForm,
  server: MinecraftServer,
): TabPayloadResult {
  const savedType = (server.server_type || 'vanilla').toLowerCase()
  switch (tabId) {
    case 'general':
      return buildGeneralTabPayload(form, server)
    case 'runtime':
      return buildRuntimeTabPayload(form, savedType)
    case 'integrations':
      return buildIntegrationsTabPayload(form, savedForm, savedType)
    case 'maintenance':
      return buildMaintenanceTabPayload(form, server)
  }
}

export function buildJavaSelectOptions(
  installedJavas: JavaRuntime[],
  recommendedMajor: number | null,
  t: (key: string, vars?: Record<string, string | number>) => string,
): { value: string; label: string }[] {
  const options: { value: string; label: string }[] = []
  const seenValues = new Set<string>()
  const seenMajors = new Set<number>()

  for (const j of installedJavas) {
    const val = j.version || (j.major ? String(j.major) : '')
    if (!val || seenValues.has(val)) continue
    seenValues.add(val)
    if (typeof j.major === 'number') seenMajors.add(j.major)
    const ltsTag = j.major === 25 ? ` [${t('servers.java_latest_lts')}]` : ''
    const recTag = j.major && j.major === recommendedMajor ? ` — ${t('servers.java_recommended')}` : ''
    options.push({
      value: val,
      label: `Java ${j.major ?? j.version} (${j.version})${ltsTag}${recTag}`,
    })
  }

  for (const ver of SUPPORTED_JAVA_LTS_VERSIONS) {
    const strVal = String(ver)
    if (seenValues.has(strVal) || seenMajors.has(ver)) continue
    seenValues.add(strVal)
    const baseLabel =
      ver === 25 ? t('java.option_lts_latest', { version: ver }) : t('java.option_lts', { version: ver })
    const recTag = ver === recommendedMajor ? ` — ${t('servers.java_recommended')}` : ''
    options.push({ value: strVal, label: `${baseLabel}${recTag}` })
  }
  return options
}

export function findConflictingPortServerNames(
  allServers: MinecraftServer[],
  serverId: string,
  portInput: string,
  effectiveServerType: string,
): string[] {
  if (effectiveServerType === 'mc_xbox_broadcast') return []
  const trimmed = String(portInput || '').trim()
  const portNum = parseInt(trimmed, 10)
  if (!trimmed || !Number.isFinite(portNum) || portNum < 1 || portNum > 65535) return []
  return allServers
    .filter(
      (s) =>
        s.id !== serverId &&
        (s.server_type || '').toLowerCase() !== 'mc_xbox_broadcast' &&
        Number(s.port) === portNum,
    )
    .map((s) => s.display_name || s.name)
}

// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server creation request payload normalizer and form data validator.
 * JA: サーバー新規作成リクエストのペイロード正規化およびフォーム入力検証モジュール。
 */

import { isProxyServerType } from '@/lib/serverTypes'
import type { ServerType } from '@/types'
import type { useCreateServerVersions } from '@/components/server/useCreateServerVersions'

export interface CreateServerFormState {
  name: string
  display_name: string
  server_type: ServerType
  mc_version: string
  java_version?: string
  max_memory: string
  min_memory: string
  port: string
  port_secondary: string
  motd: string
  auto_start_on_boot: boolean
  auto_restart_on_crash: boolean
  auto_restart: boolean
  level_seed?: string
  eula_accepted?: boolean
  jvm_args?: string
  jar_file?: string
  launch_file?: string
  rcon_enabled?: boolean
  rcon_port?: string
  max_crash_restarts?: string
  crash_restart_delay_sec?: string
  memory_max_mb?: string
  cpu_quota_percent?: string
  metrics_retention_days?: string
  maintenance_mode?: boolean
  dynmap_url?: string
  discord_webhook_url?: string
  discord_auto_start_mode?: 'backend_boot' | 'server_lifecycle' | 'manual'
  discord_chat_relay_enabled?: boolean
  discord_allowed_role_ids?: string
  discord_channel_id?: string
  discord_bot_token?: string
  discord_bot_token_mode?: 'credential' | 'direct'
  discord_bot_credential_id?: string
}

function optionalInt(raw: string | undefined): number | undefined {
  const s = (raw || '').trim()
  if (!s) return undefined
  const n = Number(s)
  return Number.isFinite(n) ? Math.trunc(n) : undefined
}

export function buildCreateServerPayload(
  form: CreateServerFormState,
  verState: ReturnType<typeof useCreateServerVersions>,
): Record<string, any> {
  const stype = form.server_type
  const isProxy = isProxyServerType(stype)
  const isBedrock = stype === 'bedrock'

  const payload: Record<string, any> = {
    ...form,
    auto_start_on_boot: Boolean(form.auto_start_on_boot),
    auto_restart_on_crash: Boolean(form.auto_restart_on_crash),
    auto_restart: Boolean(form.auto_restart_on_crash),
    eula_accepted: Boolean(form.eula_accepted),
    port: optionalInt(form.port),
    port_secondary: !isProxy ? optionalInt(form.port_secondary) : undefined,
    level_seed: form.level_seed?.trim() ? form.level_seed.trim() : undefined,
    jvm_args: form.jvm_args?.trim() || '',
    jar_file: form.jar_file?.trim() || 'server.jar',
    launch_file: form.launch_file?.trim() || '',
    rcon_enabled: isBedrock || isProxy ? false : Boolean(form.rcon_enabled),
    rcon_port: isBedrock || isProxy || !form.rcon_enabled ? undefined : optionalInt(form.rcon_port),
    max_crash_restarts: optionalInt(form.max_crash_restarts) ?? 3,
    crash_restart_delay_sec: optionalInt(form.crash_restart_delay_sec) ?? 10,
    memory_max_mb: optionalInt(form.memory_max_mb),
    cpu_quota_percent: optionalInt(form.cpu_quota_percent),
    metrics_retention_days: optionalInt(form.metrics_retention_days),
    maintenance_mode: Boolean(form.maintenance_mode),
    dynmap_url: form.dynmap_url?.trim() || '',
    discord_webhook_url: form.discord_webhook_url?.trim() || '',
    discord_auto_start_mode: form.discord_auto_start_mode || 'backend_boot',
    discord_chat_relay_enabled: form.discord_chat_relay_enabled !== false,
    discord_allowed_role_ids: form.discord_allowed_role_ids?.trim() || '',
    discord_channel_id: form.discord_channel_id?.trim() || '',
    discord_bot_token:
      form.discord_bot_token_mode === 'credential' ? '' : form.discord_bot_token?.trim() || '',
    discord_bot_credential_id:
      form.discord_bot_token_mode === 'credential'
        ? form.discord_bot_credential_id?.trim() || null
        : null,
  }

  if (stype === 'bedrock') {
    delete payload.java_version
  } else if (form.java_version && form.java_version.trim()) {
    payload.java_version = form.java_version.trim()
  } else {
    delete payload.java_version
  }

  if (stype === 'forge' && verState.forgeVersion) {
    payload.forge_version = verState.forgeVersion
    payload.jar_file = `forge-${form.mc_version}-${verState.forgeVersion}-installer.jar`
  } else if (stype === 'neoforge') {
    payload.mc_version = verState.neoforgeMcVersion || form.mc_version
    payload.neoforge_version = verState.neoforgeVersion
    payload.jar_file = `neoforge-${verState.neoforgeVersion}-installer.jar`
  } else if (stype === 'fabric') {
    payload.fabric_loader_version = verState.fabricLoaderVer
    payload.fabric_installer_version = verState.fabricInstallerVer
    payload.jar_file = 'fabric-server.jar'
  } else if (stype === 'paper' && verState.paper.selectedBuild) {
    payload.paper_build = Number(verState.paper.selectedBuild)
    payload.jar_file = `paper-${form.mc_version}-${verState.paper.selectedBuild}.jar`
  } else if (stype === 'purpur') {
    const b = verState.purpur.selectedBuild
    if (b) {
      payload.purpur_build = b
      payload.jar_file = `purpur-${form.mc_version}-${b}.jar`
    } else {
      payload.jar_file = `purpur-${form.mc_version}.jar`
    }
  } else if (stype === 'folia') {
    const b = verState.folia.selectedBuild
    if (b) {
      payload.folia_build = Number(b)
      payload.jar_file = `folia-${form.mc_version}-${b}.jar`
    } else {
      payload.jar_file = `folia-${form.mc_version}.jar`
    }
  } else if (stype === 'velocity') {
    const b = verState.proxy.velocity.selectedBuild
    if (b) {
      payload.velocity_build = Number(b)
      payload.jar_file = `velocity-${form.mc_version}-${b}.jar`
    } else {
      payload.jar_file = `velocity-${form.mc_version}.jar`
    }
  } else if (stype === 'bungeecord') {
    const bBuild = form.mc_version || 'latest'
    payload.mc_version = bBuild
    payload.build = bBuild
    payload.jar_file = 'BungeeCord.jar'
  } else if (stype === 'geyser_standalone') {
    const b = verState.proxy.geyser.selectedBuild
    if (b) {
      payload.build = String(b)
      payload.jar_file = `Geyser-Standalone-${form.mc_version}-${b}.jar`
    } else {
      payload.jar_file = `Geyser-Standalone-${form.mc_version}.jar`
    }
  } else if (stype === 'bedrock_connect') {
    payload.jar_file = `BedrockConnect-${form.mc_version}.jar`
  } else if (stype === 'mc_xbox_broadcast') {
    payload.jar_file = `MCXboxBroadcastStandalone-${form.mc_version}.jar`
  } else if (stype === 'waterdogpe') {
    payload.jar_file = `WaterdogPE-${form.mc_version}.jar`
  } else if (stype === 'viaproxy') {
    payload.jar_file = `ViaProxy-${form.mc_version}.jar`
  } else if (stype === 'youer') {
    payload.jar_file = `youer-${form.mc_version}.jar`
  } else if (stype === 'bedrock') {
    payload.mc_version = ''
    payload.jar_file = ''
    payload.launch_file = form.launch_file?.trim() || ''
    if (verState.bedrockManualUrl.trim()) {
      payload.bedrock_manual_url = verState.bedrockManualUrl.trim()
    } else {
      payload.bedrock_channel = verState.bedrockChannel
    }
  }

  return payload
}

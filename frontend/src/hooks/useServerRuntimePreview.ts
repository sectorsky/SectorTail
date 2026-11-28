// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook providing installed Java runtimes and debounced server launch command preview.
 * JA: インストール済み Java ランタイム一覧とデバウンス付き起動コマンドプレビューを提供するフック。
 */

import { useEffect, useMemo, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { javaApi, serverApi } from '@/lib/api'
import { ServerSettingsForm } from '@/lib/serverSettings'
import { buildJavaSelectOptions } from '@/lib/serverSettingsPayloads'
import { getRecommendedJava } from '@/lib/serverTypes'
import { JavaRuntime, MinecraftServer } from '@/types'

export function useServerRuntimePreview(
  server: MinecraftServer | null,
  serverId: string,
  form: ServerSettingsForm | null,
  effectiveServerType: string,
) {
  const { t } = useI18n()
  const [installedJavas, setInstalledJavas] = useState<JavaRuntime[]>([])
  const [cpuQuotaMode, setCpuQuotaMode] = useState<string | null>(null)
  const [hostMemoryTotalMb, setHostMemoryTotalMb] = useState<number | null>(null)
  const [launchPreview, setLaunchPreview] = useState('')
  const [launchFileExists, setLaunchFileExists] = useState(true)

  useEffect(() => {
    javaApi
      .installed()
      .then((res) => setInstalledJavas(res.data?.javas || []))
      .catch(() => setInstalledJavas([]))
    serverApi
      .systemInfo()
      .then((res) => {
        const mode = res.data?.cpu_quota_mode
        const memMb = res.data?.memory_total_mb
        setCpuQuotaMode(typeof mode === 'string' ? mode : null)
        setHostMemoryTotalMb(typeof memMb === 'number' && Number.isFinite(memMb) ? memMb : null)
      })
      .catch(() => {
        setCpuQuotaMode(null)
        setHostMemoryTotalMb(null)
      })
  }, [])

  const serverReady = Boolean(server?.id)
  const serverJarFile = server?.jar_file
  const serverTypeFallback = server?.server_type
  const formReady = form !== null
  const formServerType = form?.server_type
  const launchFile = form?.launch_file
  const minMemory = form?.min_memory
  const maxMemory = form?.max_memory
  const jvmArgs = form?.jvm_args
  const javaVersion = form?.java_version

  // EN: Key launch preview updates on primitive fields to prevent redundant API refetches on unrelated edits.
  // JA: 他タブ編集等での不要な再取得ループを防ぐため、起動コマンドに直結するプリミティブ値のみを依存関係にする。
  useEffect(() => {
    if (!serverReady || !formReady) return
    const timer = setTimeout(async () => {
      try {
        const res = await serverApi.launchPreview(serverId, {
          server_type: formServerType || serverTypeFallback,
          launch_file: launchFile ?? '',
          jar_file: serverJarFile,
          min_memory: minMemory ?? '1G',
          max_memory: maxMemory ?? '2G',
          jvm_args: jvmArgs ?? '',
          java_version: javaVersion || undefined,
        })
        setLaunchPreview(res.data?.command || '')
        setLaunchFileExists(res.data?.notes?.launch_file_exists !== false)
      } catch {
        // EN: Preserve previous command preview when request temporarily fails.
        // JA: プレビュー生成失敗時は直前の表示内容を維持する。
      }
    }, 300)
    return () => clearTimeout(timer)
  }, [
    serverReady,
    serverId,
    serverJarFile,
    serverTypeFallback,
    formReady,
    formServerType,
    launchFile,
    minMemory,
    maxMemory,
    jvmArgs,
    javaVersion,
  ])

  const recommendedMajor = useMemo(() => {
    if (!server) return null
    return getRecommendedJava(server.mc_version, effectiveServerType)
  }, [server, effectiveServerType])

  const javaSelectOptions = useMemo(
    () => buildJavaSelectOptions(installedJavas, recommendedMajor, t),
    [installedJavas, recommendedMajor, t],
  )

  return {
    installedJavas,
    cpuQuotaMode,
    hostMemoryTotalMb,
    recommendedMajor,
    javaSelectOptions,
    launchPreview,
    launchFileExists,
  }
}

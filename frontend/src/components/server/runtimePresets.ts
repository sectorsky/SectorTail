// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: JVM garbage collector presets and heap/RSS cross-validation helpers for runtime settings.
 * JA: ランタイム設定用の JVM ガベージコレクタプリセットおよびヒープ / RSS 整合性検証ヘルパー。
 */

import {
  extractXmxFromJvmArgsMb,
  parseJvmMemoryMb,
} from '@/components/server/createServerPresets'

/**
 * EN: Preset definition for JVM garbage collection and optimization flags.
 * JA: JVM ガベージコレクションおよび最適化フラグのプリセット定義。
 */
export interface JvmGcPreset {
  id: 'standard' | 'aikars' | 'zgc' | 'proxy_lightweight'
  labelKey: string
  descKey: string
  noteKey?: string
  args: string
}

export const JVM_GC_PRESETS: readonly JvmGcPreset[] = [
  {
    id: 'standard',
    labelKey: 'server_settings.gc_preset_standard',
    descKey: 'server_settings.gc_preset_standard_desc',
    args: '',
  },
  {
    id: 'aikars',
    labelKey: 'server_settings.gc_preset_aikars',
    descKey: 'server_settings.gc_preset_aikars_desc',
    noteKey: 'server_settings.gc_preset_aikars_note',
    args: '-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:G1ReservePercent=20 -XX:G1HeapWastePercent=5 -XX:G1MixedGCCountTarget=4 -XX:InitiatingHeapOccupancyPercent=15 -XX:G1MixedGCLiveThresholdPercent=90 -XX:G1RSetUpdatingPauseTimePercent=5 -XX:SurvivorRatio=32 -XX:+PerfDisableSharedMem -XX:MaxTenuringThreshold=1',
  },
  {
    id: 'zgc',
    labelKey: 'server_settings.gc_preset_zgc',
    descKey: 'server_settings.gc_preset_zgc_desc',
    noteKey: 'server_settings.gc_preset_zgc_note',
    args: '-XX:+UseZGC -XX:+ZGenerational',
  },
  {
    id: 'proxy_lightweight',
    labelKey: 'server_settings.gc_preset_proxy',
    descKey: 'server_settings.gc_preset_proxy_desc',
    noteKey: 'server_settings.gc_preset_proxy_note',
    args: '-XX:+UseG1GC -XX:G1HeapRegionSize=4M -XX:+UnlockExperimentalVMOptions -XX:+ParallelRefProcEnabled -XX:+AlwaysPreTouch -XX:MaxInlineLevel=15',
  },
] as const

/**
 * EN: Compute effective heap maximum (Xmx) and recommended minimum OS RSS cap to avoid premature OOM kills.
 * JA: 有効ヒープ上限 (-Xmx) と意図しない OOM キルを防ぐ推奨最小 RSS 上限を算出する。
 */
export function evaluateHeapVsRssSafety(params: {
  maxMemory: string
  jvmArgs: string
  memoryMaxMb: string
}): {
  effectiveXmxMb: number | null
  configuredRssMb: number | null
  recommendedRssMb: number | null
  isUnsafe: boolean
} {
  const effectiveXmxMb =
    extractXmxFromJvmArgsMb(params.jvmArgs) ?? parseJvmMemoryMb(params.maxMemory)
  const rawRss = (params.memoryMaxMb || '').trim()
  const configuredRssMb = /^\d+$/.test(rawRss) && Number(rawRss) > 0 ? Number(rawRss) : null

  if (effectiveXmxMb === null) {
    return {
      effectiveXmxMb: null,
      configuredRssMb,
      recommendedRssMb: null,
      isUnsafe: false,
    }
  }

  const recommendedRssMb = Math.max(effectiveXmxMb + 1024, Math.ceil(effectiveXmxMb * 1.25))
  const isUnsafe = configuredRssMb !== null && configuredRssMb < effectiveXmxMb + 1024

  return {
    effectiveXmxMb,
    configuredRssMb,
    recommendedRssMb,
    isUnsafe,
  }
}

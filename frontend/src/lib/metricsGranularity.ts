// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Helpers resolving analytics chart granularity presets and transforming aggregate bucket payloads into chart points.
 * JA: 分析チャートの粒度プリセット判定および集約バケットレスポンスのチャート点変換ヘルパー。
 */

import type { AdvancedPoint } from '@/components/metrics/AdvancedChart'

export type GranularityMode = 'auto' | 'raw' | '5m' | '1h' | '1d'
export type EffectiveGranularity = 'raw' | '5m' | '1h' | '1d'

export const AGGREGATE_FIELDS = [
  'cpu_percent',
  'memory_mb',
  'player_count',
  'tps',
  'mspt',
  'tick_lag_ms',
  'host_cpu_percent',
  'host_memory_percent',
  'disk_used_percent',
  'disk_free_mb',
  'disk_read_kbps',
  'disk_write_kbps',
  'net_sent_kbps',
  'net_recv_kbps',
  'io_wait_percent',
  'entity_count',
  'world_size_mb',
] as const

/**
 * EN: Automatically select optimal granularity based on queried hour span to balance detail and payload size.
 * JA: 取得期間（時間数）に応じて詳細度とデータ量のバランスが最適な集計粒度を自動選択する。
 */
export function resolveAutoGranularity(hours: number): EffectiveGranularity {
  if (hours <= 12) return 'raw'
  if (hours <= 48) return '5m'
  if (hours <= 720) return '1h'
  return '1d'
}

/**
 * EN: Compute effective granularity from user selector mode and active fixed/custom range.
 * JA: 選択された粒度モードおよび固定/カスタム期間から実効集計粒度を算出する。
 */
export function getEffectiveGranularity(
  mode: GranularityMode,
  hours: number,
  customRange: { startIso: string; endIso: string } | null,
): EffectiveGranularity {
  if (mode !== 'auto') return mode
  if (customRange) {
    const startMs = Date.parse(customRange.startIso)
    const endMs = Date.parse(customRange.endIso)
    const diffHours = Number.isFinite(startMs) && Number.isFinite(endMs)
      ? Math.max(1, (endMs - startMs) / 3600000)
      : 24
    return resolveAutoGranularity(diffHours)
  }
  return resolveAutoGranularity(hours)
}

interface AggregateBucketPayload {
  bucket_start: string
  sample_count: number
  quality: string
  metrics?: Record<string, { avg?: number | null }>
}

/**
 * EN: Convert backend /aggregate response buckets into AdvancedChart-compatible series points.
 * JA: バックエンドの /aggregate バケット応答を AdvancedChart 互換の時系列ポイント配列へ変換する。
 */
export function mapAggregateBucketsToPoints(
  buckets: AggregateBucketPayload[],
): AdvancedPoint[] {
  if (!Array.isArray(buckets) || !buckets.some((b) => (b.sample_count ?? 0) > 0)) {
    return []
  }
  return buckets.map((b) => {
    const m = b.metrics || {}
    const hasSamples = (b.sample_count ?? 0) > 0
    const status = !hasSamples ? 'not_running' : (b.quality === 'ok' ? 'ok' : 'partial')
    const probeStatus = hasSamples ? 'ok' : 'unavailable'
    const point: AdvancedPoint = {
      timestamp: b.bucket_start,
      sampled_at: b.bucket_start,
      collected_at: hasSamples ? b.bucket_start : null,
      duration_ms: null,
      epoch: Date.parse(b.bucket_start),
      cpu_percent: m.cpu_percent?.avg ?? null,
      memory_mb: m.memory_mb?.avg ?? null,
      player_count: m.player_count?.avg ?? null,
      tps: m.tps?.avg ?? null,
      mspt: m.mspt?.avg ?? null,
      tick_lag_ms: m.tick_lag_ms?.avg ?? null,
      player_max: null,
      host_cpu_percent: m.host_cpu_percent?.avg ?? null,
      host_memory_percent: m.host_memory_percent?.avg ?? null,
      disk_used_percent: m.disk_used_percent?.avg ?? null,
      disk_free_mb: m.disk_free_mb?.avg ?? null,
      disk_read_kbps: m.disk_read_kbps?.avg ?? null,
      disk_write_kbps: m.disk_write_kbps?.avg ?? null,
      net_sent_kbps: m.net_sent_kbps?.avg ?? null,
      net_recv_kbps: m.net_recv_kbps?.avg ?? null,
      io_wait_percent: m.io_wait_percent?.avg ?? null,
      entity_count: m.entity_count?.avg ?? null,
      tile_entity_count: null,
      world_size_mb: m.world_size_mb?.avg ?? null,
      loaded_chunks_count: null,
      host_status: probeStatus,
      disk_status: probeStatus,
      io_status: probeStatus,
      net_status: probeStatus,
      iowait_status: probeStatus,
      world_probe_status: probeStatus,
      jvm_heap_used_mb: null,
      jvm_heap_max_mb: null,
      gc_time_ms: null,
      world_load_time_ms: null,
      jvm_status: 'unavailable',
      jvm_error_code: null,
      server_state: hasSamples ? 'running' : 'stopped',
      collection_status: status,
      error_code: null,
      error_message: '',
      tps_status: m.tps?.avg != null ? 'measured' : 'not_measured',
    }
    return point
  })
}

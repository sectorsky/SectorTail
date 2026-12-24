// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Frontend anomaly detection visualizer mapping Bollinger Band deviations to chart markers.
 * JA: ボリンジャーバンド帯域外れ点をグラフイベントマーカーへ変換する異常検知可視化モジュール。
 */

import type { ChartEvent } from '@/components/metrics/MetricChart'
import type { MetricPoint } from '@/components/metrics/MetricChartGrid'

export type SensitivityLevel = 'low' | 'medium' | 'high' | 'custom'

export const SENSITIVITY_SIGMA_VALUES: Record<SensitivityLevel, number> = {
  low: 3.5,     // 偽陽性を抑える (3.5σ)
  medium: 3.0,  // 標準 (3.0σ)
  high: 2.0,    // 早期検知 (2.0σ)
  custom: 3.0,
}

export const SENSITIVITY_SPIKE_VALUES: Record<SensitivityLevel, number> = {
  low: 80,      // 80% 急変
  medium: 50,   // 50% 急変
  high: 30,     // 30% 急変
  custom: 50,
}

export interface BollingerBandData {
  epoch: number
  upper: number | null
  lower: number | null
  sma: number | null
  diff: number | null
}

const EPSILON_MAP: Record<string, number> = {
  cpu_percent: 1.5,
  memory_mb: 16.0,
  player_count: 0.8,
  tps: 0.15,
  mspt: 1.5,
}

/**
 * 時系列データからボリンジャーバンド系列 (Upper, Lower, SMA) を算出する純粋関数。
 *
 * @param data 時系列データ点配列
 * @param field 対象指標キー (例: 'cpu_percent')
 * @param windowSize 移動平均ウィンドウサイズ (既定 15 点)
 * @param k シグマ倍率 (既定 2.0)
 */
export function calculateBollingerBands(
  data: MetricPoint[],
  field: string,
  windowSize = 15,
  k = 2.0,
): Map<number, BollingerBandData> {
  const bandMap = new Map<number, BollingerBandData>()
  const buffer: number[] = []
  const eps = EPSILON_MAP[field] ?? 0.1

  for (const pt of data) {
    const raw = (pt as Record<string, any>)[field]
    const val = typeof raw === 'number' && !Number.isNaN(raw) ? raw : null

    if (val === null) {
      bandMap.set(pt.epoch, {
        epoch: pt.epoch,
        upper: null,
        lower: null,
        sma: null,
        diff: null,
      })
      continue
    }

    buffer.push(val)
    if (buffer.length > windowSize) {
      buffer.shift()
    }

    if (buffer.length >= Math.max(3, Math.floor(windowSize / 2))) {
      const n = buffer.length
      const mean = buffer.reduce((acc, x) => acc + x, 0) / n
      const variance = buffer.reduce((acc, x) => acc + (x - mean) ** 2, 0) / (n - 1 || 1)
      const std = Math.sqrt(Math.max(0, variance))
      const effStd = Math.max(std, eps)

      const upper = Math.round((mean + k * effStd) * 100) / 100
      const lower = Math.round(Math.max(0, mean - k * effStd) * 100) / 100
      const sma = Math.round(mean * 100) / 100
      const diff = Math.round((upper - lower) * 100) / 100

      bandMap.set(pt.epoch, {
        epoch: pt.epoch,
        upper,
        lower,
        sma,
        diff,
      })
    } else {
      bandMap.set(pt.epoch, {
        epoch: pt.epoch,
        upper: null,
        lower: null,
        sma: null,
        diff: null,
      })
    }
  }

  return bandMap
}

/**
 * EN: Extract Bollinger Band outlier points and return them as chart event markers.
 * JA: ボリンジャーバンドの帯域外れ点を抽出し、グラフイベントマーカー配列として返す。
 */
export function extractAnomalyEvents(
  data: MetricPoint[],
  field: string,
  bands: Map<number, BollingerBandData>,
  label: string,
): ChartEvent[] {
  const events: ChartEvent[] = []

  for (const pt of data) {
    const band = bands.get(pt.epoch)
    if (!band || band.upper === null || band.lower === null) continue

    const raw = (pt as Record<string, any>)[field]
    if (typeof raw !== 'number' || Number.isNaN(raw)) continue

    if (raw > band.upper || raw < band.lower) {
      const isHigh = raw > band.upper
      events.push({
        epoch: pt.epoch,
        type: isHigh ? 'anomaly_zscore' : 'anomaly_spike',
        label: `${label} (${raw > band.upper ? '↑' : '↓'} ${raw})`,
      })
    }
  }

  return events
}


'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook fetching backend Bollinger band and anomaly detection series with client-side fallback.
 * JA: バックエンドの異常検知・ボリンジャーバンド API を取得し、ローカル計算へのフォールバックを備えたフック。
 */

import { useEffect, useMemo, useState } from 'react'
import { metricsApi } from '@/lib/api'
import { calculateBollingerBands, extractAnomalyEvents } from '@/lib/metricsAnomaly'
import type { Metric } from '@/types'

export type AnomalySensitivity = 'low' | 'medium' | 'high'

export interface ChartPointInput extends Metric {
  epoch: number
}

export interface ChartEventMarker {
  epoch: number
  type: string
  label: string
}

interface RemoteBandPoint {
  epoch: number
  epoch_ms?: number | null
  value?: number | null
  upper?: number | null
  lower?: number | null
  sma?: number | null
  is_anomaly?: boolean
}

interface RemoteAnomalyEvent {
  epoch: number
  epoch_ms?: number | null
  type: string
  value: number
  deviation_str?: string
}

export function useChartAnomalies({
  serverId,
  data,
  primaryMetricKey,
  rangeParams,
  showBands,
  showAnomalies,
  sensitivity,
  baseEvents,
  anomalyLabel,
}: {
  serverId?: string
  data: ChartPointInput[]
  primaryMetricKey: string
  rangeParams?: Record<string, string | number>
  showBands: boolean
  showAnomalies: boolean
  sensitivity: AnomalySensitivity
  baseEvents: ChartEventMarker[]
  anomalyLabel: string
}) {
  const [remoteBands, setRemoteBands] = useState<RemoteBandPoint[] | null>(null)
  const [remoteAnomalies, setRemoteAnomalies] = useState<RemoteAnomalyEvent[] | null>(null)
  const [loading, setLoading] = useState(false)
  const rangeKey = JSON.stringify(rangeParams || {})

  useEffect(() => {
    if (!serverId || (!showBands && !showAnomalies)) {
      setRemoteBands(null)
      setRemoteAnomalies(null)
      return
    }
    let cancelled = false
    setLoading(true)
    const params: Record<string, string | number> = {
      ...(rangeParams || {}),
      metric: primaryMetricKey,
      sensitivity,
    }
    metricsApi
      .anomalies(serverId, params)
      .then((res) => {
        if (cancelled) return
        setRemoteBands(Array.isArray(res.data?.bands) ? res.data.bands : null)
        setRemoteAnomalies(Array.isArray(res.data?.anomalies) ? res.data.anomalies : null)
      })
      .catch(() => {
        if (cancelled) return
        setRemoteBands(null)
        setRemoteAnomalies(null)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [serverId, primaryMetricKey, sensitivity, showBands, showAnomalies, rangeKey])

  const localBandsMap = useMemo(() => {
    if ((!showBands && !showAnomalies) || (remoteBands && remoteBands.length > 0)) return null
    return calculateBollingerBands(data, primaryMetricKey)
  }, [showBands, showAnomalies, remoteBands, data, primaryMetricKey])

  const chartData = useMemo(() => {
    if (!showBands) return data
    if (remoteBands && remoteBands.length > 0) {
      // EN: Charts may show 5-minute or hourly averages while bands come per record, so take the closest band in reach.
      // JA: グラフは 5 分や 1 時間の平均を表示することがあり、範囲は記録ごとに届くため、近くにあるものを使う。
      const bands = remoteBands.map((band) => ({ ...band, ms: band.epoch_ms ?? Math.round(band.epoch * 1000) })).sort((x, y) => x.ms - y.ms)
      const reach = Math.max(2_000, data.length > 1 ? (data[data.length - 1].epoch - data[0].epoch) / (data.length - 1) : 0)
      let index = 0
      return data.map((pt) => {
        while (index + 1 < bands.length && Math.abs(bands[index + 1].ms - pt.epoch) <= Math.abs(bands[index].ms - pt.epoch)) index += 1
        const band = Math.abs(bands[index].ms - pt.epoch) <= reach ? bands[index] : undefined
        return { ...pt, _upper: band?.upper ?? null, _lower: band?.lower ?? null, _sma: band?.sma ?? null }
      })
    }
    if (!localBandsMap) return data
    return data.map((pt) => {
      const b = localBandsMap.get(pt.epoch)
      return { ...pt, _upper: b?.upper ?? null, _lower: b?.lower ?? null, _sma: b?.sma ?? null }
    })
  }, [showBands, data, remoteBands, localBandsMap])

  const allEvents = useMemo(() => {
    if (!showAnomalies) return baseEvents
    if (remoteAnomalies) {
      const markers: ChartEventMarker[] = remoteAnomalies.map((a) => ({
        epoch: a.epoch_ms ?? Math.round(a.epoch * 1000),
        type: a.type || 'anomaly_zscore',
        label: `${anomalyLabel} (${a.deviation_str || a.value})`,
      }))
      return [...baseEvents, ...markers]
    }
    if (!localBandsMap) return baseEvents
    const detected = extractAnomalyEvents(data, primaryMetricKey, localBandsMap, anomalyLabel)
    return [...baseEvents, ...detected]
  }, [showAnomalies, baseEvents, remoteAnomalies, localBandsMap, data, primaryMetricKey, anomalyLabel])

  return { chartData, allEvents, loading }
}

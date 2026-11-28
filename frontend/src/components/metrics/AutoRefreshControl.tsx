'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Auto-refresh interval controller for metrics dashboards with live countdown and delay tracking.
 * JA: リアルタイムカウントダウンとデータ遅延追跡を備えたメトリクス自動更新コントローラー。
 */

import { useEffect, useState } from 'react'
import { formatDuration } from '@/lib/metricsFormat'

/**
 * EN: Metrics auto-refresh control panel with selectable interval and live delay counter.
 * JA: 選択可能な更新間隔とリアルタイム遅延カウンターを備えたメトリクス自動更新パネル。
 */

interface Props {
  intervalSec: number
  onChange: (sec: number) => void
  updating: boolean
  paused: boolean
  lastUpdatedAt: number | null
  latestSampleAt: string | null
  t: (key: string, params?: Record<string, string | number>) => string
  fmtTime: (iso: string | null) => string
}

export default function AutoRefreshControl({
  intervalSec, onChange, updating, paused, lastUpdatedAt, latestSampleAt, t, fmtTime,
}: Props) {
  // EN: One-second tick tracking elapsed time since last data refresh.
  // JA: 最終更新からの経過時間を追従するための1秒ティック。
  // レンダー中に Date.now() (非純粋関数) を呼ばないよう、interval のコールバック内で
  // state 更新のみを行う。タブ非表示 (paused) または最新サンプルが無い場合は
  // タイマーを張らず、アンマウント/依存変更時に必ず clearInterval する。
  const [now, setNow] = useState<number | null>(null)
  useEffect(() => {
    if (!latestSampleAt || paused) {
      setNow(null)
      return
    }
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [latestSampleAt, paused])

  // 遅延秒数: now が無い (非表示中など) 場合は最終更新時点の値でフォールバックし、
  // 表示が null へ戻ってちらつかないようにする。
  const delaySec = (() => {
    if (!latestSampleAt) return null
    const sampleMs = Date.parse(latestSampleAt)
    if (!Number.isFinite(sampleMs)) return null
    const ref = now ?? lastUpdatedAt
    if (ref == null) return null
    return Math.max(0, Math.round((ref - sampleMs) / 1000))
  })()

  return (
    <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold text-gray-400">
      <label className="flex items-center gap-1">
        {t('analytics.refresh_label')}
        <select
          value={intervalSec}
          onChange={e => onChange(Number(e.target.value))}
          className="rounded-lg border border-pastel-blue/40 px-2 py-1 dark:bg-dream-surface dark:text-white"
        >
          <option value={0}>{t('analytics.refresh_off')}</option>
          <option value={10}>{t('analytics.refresh_sec', { value: 10 })}</option>
          <option value={30}>{t('analytics.refresh_sec', { value: 30 })}</option>
          <option value={60}>{t('analytics.refresh_sec', { value: 60 })}</option>
        </select>
      </label>
      {updating && <span className="text-pastel-blue">{t('analytics.refresh_updating')}</span>}
      {paused && <span className="text-amber-500">{t('analytics.refresh_paused_hidden')}</span>}
      {lastUpdatedAt != null && (
        <span>{t('analytics.refresh_last_updated', { value: fmtTime(new Date(lastUpdatedAt).toISOString()) })}</span>
      )}
      {latestSampleAt && (
        <span>{t('analytics.refresh_latest_sample', { value: fmtTime(latestSampleAt) })}</span>
      )}
      {delaySec != null && (
        <span className={delaySec > 60 ? 'text-amber-500' : ''}>
          {/* EN: Elapsed delay rendered with compound duration format. JA: 複合期間フォーマットによる遅延時間表示。 */}
          {t('analytics.refresh_delay', { value: formatDuration(delaySec, t) })}
        </span>
      )}
    </div>
  )
}

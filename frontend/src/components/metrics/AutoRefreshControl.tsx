'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: How often the page fetches new records, and how fresh the shown ones are.
 * JA: 新しい記録を取り直す間隔と、いま表示している記録の新しさ。
 */
import { useEffect, useState } from 'react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { formatDuration } from '@/lib/metricsFormat'

interface Props {
  intervalSec: number
  onChange: (sec: number) => void
  updating: boolean
  paused: boolean
  lastUpdatedAt: number | null
  latestSampleAt: string | null
  formatIso: (iso: string | null) => string
}

const LATE_SECONDS = 60

export default function AutoRefreshControl({ intervalSec, onChange, updating, paused, lastUpdatedAt, latestSampleAt, formatIso }: Props) {
  const { t } = useI18n()
  // EN: One-second tick tracking elapsed time since last data refresh.
  // JA: 最終更新からの経過時間を追従するための1秒ティック。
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

  // EN: While hidden, measure from the last update so the number does not flicker away.
  // JA: 画面を隠している間は最後の更新時刻から数え、表示が消えてちらつくのを防ぐ。
  const delaySec = (() => {
    if (!latestSampleAt) return null
    const sampleMs = Date.parse(latestSampleAt)
    if (!Number.isFinite(sampleMs)) return null
    const ref = now ?? lastUpdatedAt
    if (ref == null) return null
    return Math.max(0, Math.round((ref - sampleMs) / 1000))
  })()

  const details = [
    updating && t('analytics.refresh_updating'),
    paused && t('analytics.refresh_paused_hidden'),
    lastUpdatedAt != null && t('analytics.refresh_last_updated', { value: formatIso(new Date(lastUpdatedAt).toISOString()) }),
    latestSampleAt && t('analytics.refresh_latest_sample', { value: formatIso(latestSampleAt) }),
    delaySec != null && delaySec > LATE_SECONDS && t('analytics.refresh_delay', { value: formatDuration(delaySec, t) }),
  ].filter(Boolean)

  return (
    <Field label={t('analytics.refresh_label')} hint={details.join(' ・ ')}>
      <select value={intervalSec} onChange={(event) => onChange(Number(event.target.value))} className={INPUT_CLASS}>
        <option value={0}>{t('analytics.refresh_off')}</option>
        {[10, 30, 60].map((seconds) => <option key={seconds} value={seconds}>{t('analytics.refresh_sec', { value: seconds })}</option>)}
      </select>
    </Field>
  )
}

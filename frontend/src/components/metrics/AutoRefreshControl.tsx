'use client'
import { useEffect, useState } from 'react'

/**
 * [第3回追加: 改修7] 自動更新コントロール。
 *
 * - 更新間隔を選択可能 (オフ / 10秒 / 30秒 / 60秒)。
 * - 更新中・最終更新時刻・最新サンプル時刻・データ遅延 (今 - 最新サンプル)・
 *   停止中 (タブ非表示で一時停止) を表示する。
 * - タイマー管理・visibility 連動・古いレスポンスの上書き防止 (リクエスト ID)
 *   は呼び出し側 (分析画面) が行い、ここは表示と間隔選択のみを担当する。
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
  // データ遅延は「最終更新時点での Date.now() - 最新サンプル時刻」。
  // レンダー中に Date.now() (非純粋関数) を呼ばないよう、
  // 更新完了 (lastUpdatedAt の変化) をトリガーに effect 内で計算する。
  const [delaySec, setDelaySec] = useState<number | null>(null)
  useEffect(() => {
    if (!latestSampleAt) {
      setDelaySec(null)
      return
    }
    const ms = Date.now() - Date.parse(latestSampleAt)
    setDelaySec(Number.isFinite(ms) ? Math.max(0, Math.round(ms / 1000)) : null)
  }, [latestSampleAt, lastUpdatedAt])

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
          {t('analytics.refresh_delay', { value: delaySec })}
        </span>
      )}
    </div>
  )
}

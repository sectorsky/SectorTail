'use client'
import { useEffect, useState } from 'react'
import { formatDuration } from '@/lib/metricsFormat'

/**
 * [第3回追加: 改修7] 自動更新コントロール。
 *
 * - 更新間隔を選択可能 (オフ / 10秒 / 30秒 / 60秒)。
 * - 更新中・最終更新時刻・最新サンプル時刻・データ遅延 (今 - 最新サンプル)・
 *   停止中 (タブ非表示で一時停止) を表示する。
 * - タイマー管理・visibility 連動・古いレスポンスの上書き防止 (リクエスト ID)
 *   は呼び出し側 (分析画面) が行い、ここは表示と間隔選択のみを担当する。
 *
 * [TSK-03] データ遅延を秒固定表示から formatDuration (時・分・秒の複合表記) へ変更。
 * [TSK-04] 遅延表示を 1 秒ティックの now state で毎秒再計算し、
 *   最終更新時点で凍結していた表示を実時間追従へ修正。
 *   タブ非表示時はティックを停止し、アンマウント時に clearInterval する
 *   (タイマーリーク防止)。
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
  // [TSK-04] データ遅延を実時間で追従させるための 1 秒ティック。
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
          {/* [TSK-03] 秒固定から formatDuration による時・分・秒の複合表記へ。
              i18n キーは文字列埋め込み型 (遅延: {value}) に変更済み。 */}
          {t('analytics.refresh_delay', { value: formatDuration(delaySec, t) })}
        </span>
      )}
    </div>
  )
}

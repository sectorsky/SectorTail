/**
 * [今回追加: 監査 Phase1 / ダッシュボード改修9] メトリクス表示の共通フォーマッタ。
 *
 * サーバー詳細・分析画面・サマリーテーブルで共有し、書式の散逸を防ぐ。
 * 欠測 (null) は 0 として表示せず、呼び出し側の「未計測」表示に委ねる
 * (ここでは空文字を返す)。
 */

export function formatPercent(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${Math.max(0, Math.min(100, v)).toFixed(1)}%`
}

export function formatMb(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${Math.round(v)}MB`
}

export function formatKbps(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return v >= 1024 ? `${(v / 1024).toFixed(1)}MB/s` : `${v.toFixed(0)}KB/s`
}

export function formatTps(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return v.toFixed(2)
}

export function formatMs(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return `${v.toFixed(1)}ms`
}

export function formatCount(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return ''
  return String(Math.round(v))
}

/** 秒数を「1日 2時間 3分」形式へ。0 秒は 0秒相当。 */
export function formatDuration(
  seconds: number | null | undefined,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  if (seconds == null || !Number.isFinite(seconds)) return '—'
  let rest = Math.max(0, Math.floor(seconds))
  const parts: string[] = []
  const units: Array<[number, string]> = [
    [86400, t('analytics.dur_day')],
    [3600, t('analytics.dur_hour')],
    [60, t('analytics.dur_min')],
    [1, t('analytics.dur_sec')],
  ]
  for (const [sec, label] of units) {
    if (rest >= sec || (sec === 1 && parts.length === 0)) {
      const n = Math.floor(rest / sec)
      rest -= n * sec
      if (n > 0 || (sec === 1 && parts.length === 0)) parts.push(`${n}${label}`)
    }
  }
  return parts.slice(0, 3).join(' ')
}

// ── [第3回追加] 単位 (unit) ベースのフォーマッタ ────────────────
// 系列・ヒートマップ・比較で単位をキーに安全にフォーマットする。
// CPU% / MB / 人数 / TPS / ms を誤った軸で比較しないための共通土台。

export type MetricUnit = 'percent' | 'mb' | 'count' | 'tps' | 'ms' | 'kbps'

export function formatByUnit(v: number | null | undefined, unit: MetricUnit): string {
  if (v == null || !Number.isFinite(v)) return ''
  switch (unit) {
    case 'percent': return formatPercent(v)
    case 'mb': return formatMb(v)
    case 'count': return formatCount(v)
    case 'tps': return formatTps(v)
    case 'ms': return formatMs(v)
    case 'kbps': return formatKbps(v)
    default: return String(v)
  }
}

/** 単位の表示ラベル (軸・凡例用)。i18n キー経由で呼び出し側が解決する。 */
export const UNIT_LABEL_KEY: Record<MetricUnit, string> = {
  percent: 'analytics.unit_percent',
  mb: 'analytics.unit_mb',
  count: 'analytics.unit_count',
  tps: 'analytics.unit_tps',
  ms: 'analytics.unit_ms',
  kbps: 'analytics.unit_kbps',
}

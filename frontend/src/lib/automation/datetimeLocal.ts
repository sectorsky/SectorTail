// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Localized ISO datetime conversion and timezone offset utilities for automation forms.
 * JA: オートメーションフォーム向けのタイムゾーン考慮ISO日時変換およびオフセット算出関数。
 */

import { getDefaultTimezone } from '@/lib/utils'

export const FALLBACK_TIMEZONE = 'UTC'

/**
 * EN: Ensure a valid IANA timezone identifier is returned even if timezone is empty.
 * JA: schedule.timezoneが空文字列の場合でも常に有効なIANAタイムゾーン識別子を返す。
 */
export function resolveEffectiveTimezone(scheduleTz: string, globalTz?: string): string {
  return (scheduleTz && scheduleTz.trim()) || (globalTz && globalTz.trim()) || getDefaultTimezone()
}

/**
 * EN: Convert ISO timestamp string into datetime-local form value respecting timezone.
 * JA: タイムゾーンを考慮してISOタイムスタンプ文字列をdatetime-localフォーム値へ変換する。
 */
function getZonedParts(
  iso: string,
  timezone: string,
):
  | {
      year: string
      month: string
      day: string
      hour: string
      minute: string
      second: string
    }
  | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  try {
    const fmt = new Intl.DateTimeFormat('en-US', {
      timeZone: timezone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    })
    const parts = fmt.formatToParts(d)
    const out: Record<string, string> = {}
    for (const p of parts) {
      if (p.type !== 'literal') out[p.type] = p.value
    }
    // `hour` が "24" になることがあるので "00" に補正
    if (out.hour === '24') out.hour = '00'
    return {
      year: out.year,
      month: out.month,
      day: out.day,
      hour: out.hour,
      minute: out.minute,
      second: out.second || '00',
    }
  } catch {
    return null
  }
}

/**
 * EN: Calculate timezone offset in minutes for given ISO timestamp in target timezone.
 * JA: 対象タイムゾーンにおける指定ISO日時のオフセット（分）を算出する。
 */
function getTimezoneOffsetMinutes(iso: string, timezone: string): number {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return 0
  const parts = getZonedParts(iso, timezone)
  if (!parts) return 0
  // 対象 TZ で見た壁時計を UTC として一旦解釈
  const asUtc = Date.UTC(
    Number(parts.year),
    Number(parts.month) - 1,
    Number(parts.day),
    Number(parts.hour),
    Number(parts.minute),
    Number(parts.second),
  )
  // 元の時刻 (絶対時刻) との差 = 対象 TZ のオフセット (ミリ秒)
  const diffMs = asUtc - d.getTime()
  return Math.round(diffMs / 60000)
}

function pad2(n: number | string): string {
  const s = String(n)
  return s.length >= 2 ? s : '0' + s
}

function formatOffset(offsetMinutes: number): string {
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const abs = Math.abs(offsetMinutes)
  const h = Math.floor(abs / 60)
  const m = abs % 60
  return `${sign}${pad2(h)}:${pad2(m)}`
}

/**
 * EN: Parse ISO 8601 timestamp into Date and effective target timezone identifier.
 * JA: タイムゾーン情報付きISO 8601タイムスタンプをDateオブジェクトと有効タイムゾーン名へパースする。
 */
export function isoToDatetimeLocal(iso: string, timezone: string): string {
  if (!iso) return ''
  // naive (タイムゾーン無し) はそのまま壁時計として返す (旧データ互換)
  // 例: "2026-06-23T18:00" → そのまま "2026-06-23T18:00"
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(iso)) {
    return iso.slice(0, 16)
  }
  const parts = getZonedParts(iso, timezone)
  if (!parts) return ''
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

/**
 * `datetime-local` の入力値 ("YYYY-MM-DDTHH:MM") を、指定 TZ における壁時計として解釈し、
 * タイムゾーンオフセット付き ISO8601 ("YYYY-MM-DDTHH:MM:SS+09:00") へ変換する。
 *
 * 入力が空のときは "" を返す。
 *
 * 重要: 「ローカル壁時計をそのまま埋め込む」のがポイント。
 *       `new Date(...)` を経由するとブラウザのローカル TZ で解釈されてしまう。
 */
export function datetimeLocalToIso(value: string, timezone: string): string {
  if (!value) return ''
  // 期待フォーマット: YYYY-MM-DDTHH:MM (秒は無いのが普通)
  const m = value.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/)
  if (!m) return ''
  const [, y, mo, d, hh, mm, ss] = m
  const second = ss ?? '00'
  // 一旦 UTC として解釈して、対象 TZ のオフセットを得る
  // (DST 境界の正確さよりも、入力した壁時計をそのまま保持することを優先)
  const probe = `${y}-${mo}-${d}T${hh}:${mm}:${second}Z`
  const offsetMin = getTimezoneOffsetMinutes(probe, timezone)
  // probe は UTC 解釈のため、対象 TZ から見たオフセットを「ユーザー入力時刻のオフセット」に
  // 流用する: ユーザーが「対象 TZ で hh:mm」と言ったので、そのまま +offset を付ける
  const offsetStr = formatOffset(offsetMin)
  return `${y}-${mo}-${d}T${hh}:${mm}:${second}${offsetStr}`
}

/**
 * EN: Re-encode datetime value into new timezone preserving local clock wall-time.
 * JA: タイムゾーン変更時にローカル壁時計時刻を維持したまま新タイムゾーンで再エンコードする。
 */
export function reencodeIsoForTimezone(
  iso: string,
  oldTimezone: string,
  newTimezone: string,
): string {
  if (!iso) return ''
  // 旧 TZ における壁時計を取得 → 新 TZ で同じ壁時計として再エンコード
  const local = isoToDatetimeLocal(iso, oldTimezone)
  if (!local) return ''
  return datetimeLocalToIso(local, newTimezone)
}

/**
 * EN: Format ISO datetime value for natural language summary display in target timezone.
 * JA: 自然文表示向けにISO日時を対象タイムゾーンの壁時計時刻およびタイムゾーン名として整形する。
 */
export function formatIsoForDisplay(iso: string, timezone: string): string {
  if (!iso) return ''
  const parts = getZonedParts(iso, timezone)
  if (!parts) return iso
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute} (${timezone})`
}

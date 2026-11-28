// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Timezone-aware date and time formatting utilities for chart axes, tooltips, and logs.
 * JA: グラフ軸、ツールチップ、およびログ表示向けのタイムゾーン考慮日時フォーマット関数群。
 */

/** 壁時計時刻 (YYYY-MM-DDTHH:mm) を tz における瞬間の UTC ISO 文字列へ変換する。 */
export function wallTimeToUtcIso(wall: string, timeZone: string): string | null {
  if (!wall) return null
  try {
    const base = wall.length === 16 ? `${wall}:00Z` : `${wall}Z`
    const naive = new Date(base)
    if (Number.isNaN(naive.getTime())) return null

    const fmt = new Intl.DateTimeFormat('en-CA', {
      timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    })
    const offsetAt = (instant: number): number => {
      const parts = fmt.formatToParts(new Date(instant))
      const get = (type: string) => parts.find(p => p.type === type)?.value ?? '0'
      const hour = get('hour') === '24' ? '00' : get('hour')
      const wallAsUtc = Date.parse(
        `${get('year')}-${get('month')}-${get('day')}T${hour}:${get('minute')}:${get('second')}Z`,
      )
      return wallAsUtc - instant
    }
    // 1 パス目で概算オフセット、2 パス目で DST 境界の誤差を吸収する。
    const first = naive.getTime() - offsetAt(naive.getTime())
    const utc = naive.getTime() - offsetAt(first)
    return new Date(utc).toISOString()
  } catch {
    return null
  }
}

/**
 * EN: Format epoch millisecond timestamp into display timezone label.
 * JA: エポックミリ秒をタイムゾーン考慮の表示ラベル文字列へ変換する。
 */
export function formatEpochInTz(
  epoch: number,
  timeZone: string,
  locale: string,
  showDate: boolean,
): string {
  try {
    const opts: Intl.DateTimeFormatOptions = showDate
      ? { timeZone, month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }
      : { timeZone, hour: '2-digit', minute: '2-digit' }
    return new Intl.DateTimeFormat(locale, opts).format(new Date(epoch))
  } catch {
    return new Date(epoch).toISOString()
  }
}

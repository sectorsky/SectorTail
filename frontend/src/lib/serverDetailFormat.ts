// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure formatting, decoding, and safe clipboard helpers for server detail overview displays.
 * JA: サーバー詳細概要表示向けの純粋フォーマット・MOTD復元・安全クリップボードコピー関数群。
 */

/**
 * EN: Format ISO timestamp into localized HH:mm label under the target timezone.
 * JA: ISO 日時文字列を指定タイムゾーンの「時:分」表記へフォーマット。
 */
export function toTzLabel(iso: string, tz: string, locale: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

/**
 * EN: Parse JVM memory strings (e.g. "2G", "1024M") into megabyte numbers.
 * JA: JVM メモリ設定文字列（例: "2G", "1024M"）を MB 数値へ換算。
 */
export function parseJvmMemoryToMb(raw: string | number | null | undefined): number | null {
  if (raw == null) return null
  if (typeof raw === 'number') return Number.isFinite(raw) ? raw : null
  const s = String(raw).trim()
  if (!s) return null
  const m = s.match(/^(\d+(?:\.\d+)?)\s*([kKmMgGtT])?[bB]?$/)
  if (!m) return null
  const num = parseFloat(m[1])
  const unit = (m[2] || '').toLowerCase()
  switch (unit) {
    case 'k': return num / 1024
    case 'g': return num * 1024
    case 't': return num * 1024 * 1024
    case 'm':
    case '': return unit === '' ? num / (1024 * 1024) : num
    default: return num
  }
}

/**
 * EN: Format megabytes into concise MB/GB value and unit pair.
 * JA: MB 値を読みやすい値と単位（MB / GB）オブジェクトに整形。
 */
export function formatMemoryValue(mb: number | null): { value: string; unit: 'MB' | 'GB' } {
  if (mb == null || !Number.isFinite(mb)) return { value: '—', unit: 'MB' }
  if (mb >= 1024) {
    const gb = mb / 1024
    const value = Number.isInteger(gb) ? String(gb) : gb.toFixed(1)
    return { value, unit: 'GB' }
  }
  return { value: String(Math.round(mb)), unit: 'MB' }
}

/**
 * EN: Format ISO timestamp into full date and time with seconds for tooltips.
 * JA: ツールチップ表示用に年月日と時分秒を含む日時文字列へフォーマット。
 */
export function toFullDateTimeLabel(iso: string, tz: string, locale: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

/**
 * EN: Split last started timestamp into localized date and time strings for compact cards.
 * JA: カード表示での改行レイアウト用に最終起動日時を日付と時刻へ分割。
 */
export function splitLastStartedLabel(
  iso: string,
  tz: string,
  locale: string,
  t: (key: string, params?: Record<string, string | number>) => string,
): { date: string; time: string } {
  if (!iso) return { date: '', time: '' }
  try {
    const parts = new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).formatToParts(new Date(iso))
    const get = (type: string) => parts.find(p => p.type === type)?.value ?? ''
    return {
      date: t('server_detail.last_started_date_full', {
        year: get('year'),
        month: get('month'),
        day: get('day'),
      }),
      time: t('server_detail.last_started_time_with_sec', {
        hour: get('hour'),
        minute: get('minute'),
        second: get('second'),
      }),
    }
  } catch {
    return { date: iso.slice(0, 10), time: iso.slice(11, 19) }
  }
}

/**
 * EN: Format uptime seconds into localized string showing up to two largest units.
 * JA: 連続稼働秒数を最大 2 単位までのローカライズ文字列へ整形。
 */
export function formatUptime(
  totalSeconds: number,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  const units: { seconds: number; key: string }[] = [
    { seconds: 86400, key: 'server_detail.uptime_unit_day' },
    { seconds: 3600, key: 'server_detail.uptime_unit_hour' },
    { seconds: 60, key: 'server_detail.uptime_unit_minute' },
    { seconds: 1, key: 'server_detail.uptime_unit_second' },
  ]
  const parts: string[] = []
  let rest = Math.max(0, Math.floor(totalSeconds))
  for (const unit of units) {
    if (parts.length >= 2) break
    const value = Math.floor(rest / unit.seconds)
    if (value > 0 || (parts.length === 0 && unit.seconds === 1)) {
      parts.push(t('server_detail.uptime_part', { value, unit: t(unit.key) }))
      rest -= value * unit.seconds
    }
  }
  return parts.join(' ')
}

/**
 * EN: Decode database-stored MOTD escape sequences into readable preview text.
 * JA: DB 保存形式の MOTD 文字列を表示用テキストへ復元。
 */
export function decodeStoredMotd(stored: string, isBedrock: boolean): string {
  if (!stored) return ''
  if (isBedrock) return stored.replace(/\r?\n+/g, ' ').trim()
  let s = stored.replace(/\\u00a7/gi, '\u00A7').replace(/§/g, '\u00A7').replace(/\\n/g, '\n')
  s = s.replace(/\\u([0-9a-fA-F]{4})/g, (_m, hex) => String.fromCharCode(parseInt(hex, 16)))
  return s
}

/**
 * EN: Build copyable Minecraft server address omitting default Java port 25565 when applicable.
 * JA: Java 既定ポート 25565 の省略に対応したコピー用接続アドレス文字列を生成。
 */
export function getConnectionAddress(port: number, hostname: string, isBedrock = false): string {
  if (!hostname) return ''
  if (!isBedrock && port === 25565) return hostname
  return `${hostname}:${port}`
}

/**
 * EN: Copy text to clipboard with fallback for non-HTTPS LAN origins.
 * JA: HTTPS 以外の LAN 環境向けフォールバックを含むクリップボードコピー関数。
 */
export async function copyTextSafe(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // EN: Fall back to temporary textarea selection. JA: クリップボード API 拒否時は代替処理へ。
  }
  try {
    if (typeof document === 'undefined') return false
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', 'true')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}

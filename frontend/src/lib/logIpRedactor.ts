// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Client-side IPv4/IPv6 log redaction helper and server log option formatter.
 * JA: クライアント側 IPv4/IPv6 ログマスク処理およびサーバーログ選択表示フォーマッタ。
 */

import { formatBytes } from '@/lib/utils'
import type { ServerLogFileItem } from '@/types'

const IPV4_REDACT_RE =
  /(?<![0-9A-Za-z_])(\/?)(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?::\d{1,5})?(?![0-9A-Za-z_.])/g

const BRACKETED_IPV6_REDACT_RE =
  /\[([0-9A-Fa-f:.]+)(?:%[A-Za-z0-9_.-]+)?\](?::\d{1,5})?/g

const UNBRACKETED_IPV6_REDACT_RE =
  /(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f:]*::(?:[0-9A-Fa-f:.]*[0-9A-Fa-f])?|(?:[0-9A-Fa-f]{1,4}:){6,7}(?:[0-9A-Fa-f]{1,4}|(?:\d{1,3}\.){3}\d{1,3}))(?:%[A-Za-z0-9_.-]+)?(?![0-9A-Fa-f:])/g

function looksLikeIpv6Candidate(raw: string): boolean {
  const ip = raw.split('%', 1)[0]
  if (!ip.includes(':')) return false
  if (ip === '::') return true
  if (ip.includes('::')) {
    const halves = ip.split('::')
    return halves.length === 2
  }
  return ip.split(':').length >= 7
}

/**
 * EN: Redact IPv4 and IPv6 addresses (preserving non-IP timestamps and versions) when IP masking is enabled.
 * JA: IP マスク有効時にタイムスタンプやバージョン文字列を誤置換せず IPv4/IPv6 アドレスを [REDACTED_IP] へ置換する。
 */
export function redactLogIpAddresses(text: string): string {
  if (!text) return text
  const maskedV6Bracket = text.replace(BRACKETED_IPV6_REDACT_RE, (full, inner: string) =>
    looksLikeIpv6Candidate(inner) ? '[REDACTED_IP]' : full,
  )
  const maskedV6 = maskedV6Bracket.replace(UNBRACKETED_IPV6_REDACT_RE, (full) =>
    looksLikeIpv6Candidate(full) ? '[REDACTED_IP]' : full,
  )
  return maskedV6.replace(IPV4_REDACT_RE, (_m, slash: string) => `${slash || ''}[REDACTED_IP]`)
}

/**
 * EN: Format a file item label with human-readable byte size and localized timestamp for dropdown options.
 * JA: プルダウン選択肢向けにファイル名・サイズ・更新日時を整形したラベル文字列を生成する。
 */
export function formatLogOptionLabel(
  item: ServerLogFileItem,
  locale: string,
  timezone: string,
  t: (key: string, params?: Record<string, string | number>) => string,
): string {
  const displayName = item.id === '__memory_console__' ? t('server_logs.memory_console_name') : item.name
  const sizeStr = formatBytes(item.size_bytes)
  if (!item.modified_at) return `${displayName} (${sizeStr})`
  try {
    const dt = new Intl.DateTimeFormat(locale, {
      timeZone: timezone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(item.modified_at))
    return `${displayName} (${sizeStr} · ${dt})`
  } catch {
    return `${displayName} (${sizeStr} · ${item.modified_at.slice(0, 16).replace('T', ' ')})`
  }
}

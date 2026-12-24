// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Finds global IP addresses in a text and covers most of them. They locate a home roughly, so they are not shown
 *     until asked for; addresses inside the home and host names are left as they are.
 * JA: 文字列に含まれるグローバル IP アドレスを見つけ、大部分を伏せる。おおまかな所在地の手がかりになるため、
 *     求められるまで表示しない。家の中のアドレスとホスト名はそのまま表示する。
 */
const IPV4 = /(?<![\d.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d.]*\d)/g
const IPV6 = /(?<![\w:])[0-9a-f]{1,4}(?::[0-9a-f]{0,4}){2,7}(?![\w:])/gi
const HIDDEN = '•••'

/** EN: Address blocks that are not reachable from the internet. JA: インターネットから到達できないアドレス。 */
function isGlobalIpv4(a: number, b: number, c: number, d: number): boolean {
  if ([a, b, c, d].some((part) => part > 255)) return false
  if (a === 0 || a === 10 || a === 127 || a >= 224) return false
  if (a === 100 && b >= 64 && b <= 127) return false
  if (a === 169 && b === 254) return false
  if (a === 172 && b >= 16 && b <= 31) return false
  return !(a === 192 && b === 168)
}

const isGlobalIpv6 = (address: string): boolean => /^[23][0-9a-f]{3}:/i.test(address)

export function maskGlobalIps(text: string): string {
  return text
    .replace(IPV4, (match, a: string, b: string, c: string, d: string) => (isGlobalIpv4(+a, +b, +c, +d) ? `${a}.${b}.${HIDDEN}.${HIDDEN}` : match))
    .replace(IPV6, (match) => (isGlobalIpv6(match) ? `${match.split(':').slice(0, 2).join(':')}:${HIDDEN}` : match))
}

export const hasGlobalIp = (text: string): boolean => maskGlobalIps(text) !== text

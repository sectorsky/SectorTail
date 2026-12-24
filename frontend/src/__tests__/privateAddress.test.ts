// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tests that only addresses pointing at a home from outside are covered.
 * JA: 外から自宅を指すアドレスだけが伏せられることを検証する。
 */
import { expect, it } from 'vitest'
import { hasGlobalIp, maskGlobalIps } from '@/lib/privateAddress'

it.each([
  ['203.0.114.7:25565', '203.0.•••.•••:25565'],
  ['TCP 25565 → 8.8.4.4:25565', 'TCP 25565 → 8.8.•••.•••:25565'],
  ['2001:db8:85a3::8a2e:370:7334', '2001:db8:•••'],
  ['[2400:4050::1]:19132', '[2400:4050:•••]:19132'],
])('covers %s', (text, expected) => {
  expect(maskGlobalIps(text)).toBe(expected)
  expect(hasGlobalIp(text)).toBe(true)
})

it.each(['192.168.1.20:25565', '10.0.0.2', '172.20.0.9', '100.64.3.3', '127.0.0.1', '169.254.1.1', 'fd00::1', 'fe80::1', 'play.example.com:25565', '1.21.4', '12:34:56', '999.1.1.1', ''])(
  'leaves %s as it is',
  (text) => expect(maskGlobalIps(text)).toBe(text),
)

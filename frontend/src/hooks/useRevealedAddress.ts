// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Keeps a global IP address covered until the reader asks for it. Nothing is stored, so it is covered again when
 *     the page is opened next time or the address changes.
 * JA: グローバル IP アドレスを、利用者が求めるまで伏せておく。状態は保存しないため、次に画面を開いたときや
 *     アドレスが変わったときは、再び伏せた状態に戻る。
 */
import { useState } from 'react'
import { hasGlobalIp, maskGlobalIps } from '@/lib/privateAddress'

export function useRevealedAddress(text: string) {
  const [revealedText, setRevealedText] = useState<string | null>(null)
  const isPrivate = hasGlobalIp(text)
  const hidden = isPrivate && revealedText !== text
  return {
    isPrivate,
    hidden,
    shown: hidden ? maskGlobalIps(text) : text,
    toggle: () => setRevealedText(hidden ? text : null),
  }
}

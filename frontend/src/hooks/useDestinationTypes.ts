// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Which types of destination can be written directly, as reported by the server.
 * JA: 直接書き込める保存先の種別。サーバーが返す情報を使う。
 */
import { useEffect, useState } from 'react'
import { backupDestApi } from '@/lib/api'
import { logger } from '@/lib/logger'

let known: ReadonlySet<string> | null = null

export function useDirectWriteTypes(): ReadonlySet<string> | null {
  const [types, setTypes] = useState(known)
  useEffect(() => {
    if (known) return
    let active = true
    backupDestApi.types()
      .then(({ data }) => {
        known = new Set<string>((data?.types || []).filter((entry: { direct_write?: boolean }) => entry.direct_write).map((entry: { type: string }) => entry.type))
        if (active) setTypes(known)
      })
      .catch((error) => logger.warn('[backup] destination types unavailable', error))
    return () => { active = false }
  }, [])
  return types
}

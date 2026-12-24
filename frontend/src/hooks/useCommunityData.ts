'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Content of the support and contributors pages. Both can be opened before signing in, so no session is involved.
 * JA: 支援ページと貢献者ページの内容を読み込む。どちらもログイン前に開けるため、セッションは使わない。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { getApiBase } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

export function useCommunityData<T>(page: 'support' | 'contributors') {
  const { t } = useI18n()
  const tRef = useRef(t)
  useEffect(() => { tRef.current = t })
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const response = await fetch(`${getApiBase()}/api/community/${page}`, { cache: 'no-store' })
      const body = await response.json().catch(() => null)
      if (!response.ok) throw { response: { status: response.status, data: { detail: body?.detail } } }
      setData(body as T)
    } catch (err) {
      setError(extractErrorMessage(err, tRef.current('community.load_error'), tRef.current))
    }
  }, [page])
  useEffect(() => { void load() }, [load])

  return { data, error, reload: load }
}

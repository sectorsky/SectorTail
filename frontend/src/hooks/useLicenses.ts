'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Licenses of the software SectorTail is built on. The list is loaded once and kept, the texts are loaded one at a
 *     time, and the whole is loaded again when the files change on the server.
 * JA: SectorTail が使っているソフトウェアのライセンス。一覧は 1 度だけ読み込んで保持し、条文は 1 件ずつ読み込む。
 *     サーバー側のファイルが変わったときは、全体を読み込み直す。
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { getApiBase } from '@/lib/api'
import type { AppInfo } from '@/lib/appInfo'
import { extractErrorMessage } from '@/lib/utils'

export type Ecosystem = 'node' | 'python'
export type LicenseRecord = Record<string, unknown>

interface LicenseSummary {
  app?: Partial<AppInfo>
  node: LicenseRecord[]
  python: LicenseRecord[]
  etag?: string
}

export type LicenseDetailState = { status: 'loading' } | { status: 'ok'; data: LicenseRecord } | { status: 'error'; message: string }

const TIMEOUT_MS = 8000
const CHECK_INTERVAL_MS = 30_000

async function fetchJson(path: string): Promise<unknown> {
  const response = await fetch(`${getApiBase()}/api/licenses/${path}`, { signal: AbortSignal.timeout(TIMEOUT_MS) })
  const data = await response.json().catch(() => null)
  if (!response.ok) throw { response: { status: response.status, data: { detail: data?.detail } } }
  return data
}

export function useLicenses(open: boolean) {
  const { t } = useI18n()
  const [summary, setSummary] = useState<LicenseSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [details, setDetails] = useState<Record<string, LicenseDetailState>>({})
  const requested = useRef(new Set<string>())
  const tRef = useRef(t)
  useEffect(() => { tRef.current = t })

  const describe = useCallback((err: unknown): string => {
    const { name, response } = (err ?? {}) as { name?: string; response?: unknown }
    if (name === 'AbortError' || name === 'TimeoutError') return tRef.current('licenses.api.timeout')
    return response ? extractErrorMessage(err, tRef.current('licenses.api.unavailable'), tRef.current) : tRef.current('licenses.api.network_error')
  }, [])

  const reload = useCallback(() => {
    requested.current.clear()
    setDetails({})
    setSummary(null)
    setError(null)
    setAttempt((count) => count + 1)
  }, [])

  const loaded = summary !== null
  useEffect(() => {
    if (!open || loaded) return
    let active = true
    setError(null)
    fetchJson('summary')
      .then((data) => {
        const found = data as LicenseSummary | null
        if (!Array.isArray(found?.node) || !Array.isArray(found.python)) throw { response: { status: 200, data: { detail: null } } }
        if (active) setSummary(found)
      })
      .catch((err) => { if (active) setError(describe(err)) })
    return () => { active = false }
  }, [attempt, describe, loaded, open])

  const etag = summary?.etag
  useEffect(() => {
    if (!open || !etag) return
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'visible') return
      // EN: A failed check is simply repeated next time. JA: 確認に失敗した場合は、次の回にもう一度確かめる。
      fetchJson('meta').then((data) => {
        const next = (data as { etag?: string } | null)?.etag
        if (next && next !== etag) reload()
      }).catch(() => {})
    }, CHECK_INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [etag, open, reload])

  const loadDetail = useCallback(async (ecosystem: Ecosystem, id: string) => {
    const key = `${ecosystem}:${id}`
    if (requested.current.has(key)) return
    requested.current.add(key)
    const put = (state: LicenseDetailState) => setDetails((current) => ({ ...current, [key]: state }))
    put({ status: 'loading' })
    try {
      put({ status: 'ok', data: (await fetchJson(`${ecosystem}/detail?id=${encodeURIComponent(id)}`)) as LicenseRecord })
    } catch (err) {
      requested.current.delete(key)
      put({ status: 'error', message: describe(err) })
    }
  }, [describe])

  return { summary, error, details, loadDetail, reload }
}

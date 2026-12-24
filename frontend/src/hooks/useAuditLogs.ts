'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing paginated, multi-filter audit log queries, metadata, and CSV/JSON export downloads.
 * JA: ページネーション・多軸フィルタ・CSV/JSON エクスポートを備えた監査ログ管理用カスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { useAppSettings } from '@/contexts/SettingsContext'
import { auditApi } from '@/lib/api'
import { wallTimeToUtcIso } from '@/lib/datetimeTz'

export interface AuditLogItem {
  id: number
  user_id: string | null
  actor_name: string
  action: string
  target: string
  detail: string
  ip_address: string
  timestamp: string
  server_id?: string | null
}

export interface AuditFilters {
  keyword: string
  action: string
  actor: string
  ip: string
  detailQuery: string
  dateFrom: string
  dateTo: string
}

const DEFAULT_FILTERS: AuditFilters = {
  keyword: '',
  action: '',
  actor: '',
  ip: '',
  detailQuery: '',
  dateFrom: '',
  dateTo: '',
}

/**
 * EN: Moment a chosen day begins, or the last moment before the next day begins, on the clock the screen uses.
 * JA: 選んだ日が始まる時刻、または次の日が始まる直前の時刻。画面の表示に使うタイムゾーンで求める。
 */
export function dayBoundary(day: string, timezone: string, edge: 'start' | 'end'): string | undefined {
  if (!day) return undefined
  if (edge === 'start') return wallTimeToUtcIso(`${day}T00:00`, timezone) ?? day
  const next = new Date(Date.parse(`${day}T00:00:00Z`) + 86_400_000).toISOString().slice(0, 10)
  const start = wallTimeToUtcIso(`${next}T00:00`, timezone)
  return start ? new Date(Date.parse(start) - 1).toISOString() : day
}

function buildFilterParams(filters: AuditFilters, timezone: string): Record<string, string | undefined> {
  return {
    keyword: filters.keyword.trim() || undefined,
    action: filters.action || undefined,
    actor: filters.actor.trim() || undefined,
    ip: filters.ip.trim() || undefined,
    detail_q: filters.detailQuery.trim() || undefined,
    date_from: dayBoundary(filters.dateFrom, timezone, 'start'),
    date_to: dayBoundary(filters.dateTo, timezone, 'end'),
  }
}

export function useAuditLogs(t: (key: string, params?: Record<string, string | number>) => string) {
  const { timezone } = useAppSettings()
  const [logs, setLogs] = useState<AuditLogItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [exporting, setExporting] = useState<'csv' | 'json' | null>(null)
  const [actions, setActions] = useState<string[]>([])
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(50)
  const [filters, setFilters] = useState<AuditFilters>(DEFAULT_FILTERS)
  const [appliedFilters, setAppliedFilters] = useState<AuditFilters>(DEFAULT_FILTERS)
  const requestSeqRef = useRef(0)

  const load = useCallback(async (targetPage = page, targetSize = pageSize, targetFilters = appliedFilters) => {
    const seq = ++requestSeqRef.current
    setLoading(true)
    try {
      const params: Record<string, string | number | undefined> = {
        offset: (targetPage - 1) * targetSize,
        ...buildFilterParams(targetFilters, timezone),
      }
      const res = await auditApi.list(targetSize, params)
      if (seq !== requestSeqRef.current) return
      const rows = Array.isArray(res.data) ? (res.data as AuditLogItem[]) : []
      const headerTotal = Number(res.headers?.['x-total-count'] ?? rows.length)
      setLogs(rows)
      setTotal(Number.isFinite(headerTotal) ? headerTotal : rows.length)
    } catch {
      if (seq === requestSeqRef.current) {
        toast.error(t('audit.load_failed'))
      }
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading(false)
      }
    }
  }, [appliedFilters, page, pageSize, t, timezone])

  useEffect(() => {
    void load(page, pageSize, appliedFilters)
  }, [appliedFilters, load, page, pageSize])

  useEffect(() => {
    auditApi.actions()
      .then((res) => {
        const values = Array.isArray(res.data) ? res.data : (res.data?.actions ?? [])
        setActions(values.filter((v: unknown): v is string => typeof v === 'string' && v.length > 0))
      })
      .catch(() => setActions([]))
  }, [])

  function updateFilter<K extends keyof AuditFilters>(key: K, value: AuditFilters[K]) {
    setFilters((prev) => ({ ...prev, [key]: value }))
    if (key === 'action') {
      const next = { ...filters, action: value }
      setPage(1)
      setAppliedFilters(next)
    }
  }

  function applySearch() {
    setPage(1)
    setAppliedFilters({ ...filters })
  }

  function resetFilters() {
    setFilters(DEFAULT_FILTERS)
    setPage(1)
    setAppliedFilters(DEFAULT_FILTERS)
  }

  function changePageSize(nextSize: number) {
    setPage(1)
    setPageSize(nextSize)
  }

  async function exportLogs(format: 'csv' | 'json') {
    setExporting(format)
    try {
      const res = await auditApi.exportLogs(format, {
        ...buildFilterParams(appliedFilters, timezone),
        limit: 5000,
      })
      const blob = res.data instanceof Blob ? res.data : new Blob([res.data])
      const url = URL.createObjectURL(blob)
      try {
        const anchor = document.createElement('a')
        anchor.href = url
        anchor.download = `audit_logs.${format}`
        document.body.appendChild(anchor)
        anchor.click()
        anchor.remove()
      } finally {
        URL.revokeObjectURL(url)
      }
      toast.success(t('audit.export_success'))
    } catch {
      toast.error(t('audit.export_failed'))
    } finally {
      setExporting(null)
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return {
    logs,
    total,
    loading,
    exporting,
    actions,
    page,
    setPage,
    pageSize,
    changePageSize,
    totalPages,
    filters,
    updateFilter,
    applySearch,
    resetFilters,
    refresh: () => void load(page, pageSize, appliedFilters),
    exportLogs,
  }
}

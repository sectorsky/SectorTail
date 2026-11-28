'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing paginated, multi-filter audit log queries, metadata, and CSV/JSON export downloads.
 * JA: ページネーション・多軸フィルタ・CSV/JSON エクスポートを備えた監査ログ管理用カスタムフック。
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'

import { auditApi } from '@/lib/api'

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

function buildFilterParams(filters: AuditFilters): Record<string, string | undefined> {
  return {
    keyword: filters.keyword.trim() || undefined,
    action: filters.action || undefined,
    actor: filters.actor.trim() || undefined,
    ip: filters.ip.trim() || undefined,
    detail_q: filters.detailQuery.trim() || undefined,
    date_from: filters.dateFrom || undefined,
    date_to: filters.dateTo || undefined,
  }
}

export function useAuditLogs(t: (key: string, params?: Record<string, string | number>) => string) {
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
        ...buildFilterParams(targetFilters),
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
  }, [appliedFilters, page, pageSize, t])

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
        ...buildFilterParams(appliedFilters),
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

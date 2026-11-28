'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook aggregating candidate values for exclusive groups, server types, statuses, and custom tags.
 * JA: 排他グループ名、サーバー種別、稼働ステータス、およびカスタムタグの候補一覧を集計するカスタムフック。
 */

import { useEffect, useMemo, useState } from 'react'
import { schedulerApi, serverTagApi } from '@/lib/api'

/**
 * EN: Fixed set of recognized server runtime statuses for filter tags.
 * JA: フィルタータグとして利用される確定済みサーバー稼働ステータス定数一覧。
 */
export const FIXED_STATUS_TAGS: readonly string[] = [
  'running',
  'stopped',
  'starting',
  'stopping',
  'crashed',
  'lost',
] as const

export interface ServerTagGroups {
  /**
   * EN: Tags derived from server platform types.
   * JA: サーバープラットフォーム種別に由来するタグ。
   */
  typeTags: string[]
  /**
   * EN: Static runtime status tags.
   * JA: 常時選択可能な静的稼働ステータスタグ。
   */
  statusTags: string[]
  /**
   * EN: User-defined custom server tags.
   * JA: サーバー設定で手動登録されたユーザー定義タグ。
   */
  customTags: string[]
}

export interface ExecutionCandidates {
  exclusiveGroups: string[]
  /**
   * EN: Flat array of deduplicated tags for backward compatibility.
   * JA: 後方互換用の重複排除済みフラットタグ配列。
   */
  serverTags: string[]
  /**
   * EN: Categorized tag groups for sectioned rendering.
   * JA: グループ別表示用の分類済みタグコレクション。
   */
  serverTagGroups: ServerTagGroups
}

interface ServerLite {
  id?: string
  server_type?: string
  status?: string
}

function extractGroups(profiles: any[]): string[] {
  const groups = new Set<string>()
  for (const p of profiles || []) {
    try {
      const cfg = JSON.parse(p?.trigger_config || '{}') || {}
      const g = cfg?.execution?.exclusive_group
      if (typeof g === 'string' && g.trim()) groups.add(g.trim())
    } catch {
      /* 壊れた JSON は無視 */
    }
  }
  return Array.from(groups).sort()
}

export function useExecutionCandidates(servers: ServerLite[] | undefined): ExecutionCandidates {
  const [profileGroups, setProfileGroups] = useState<string[]>([])
  const [customTags, setCustomTags] = useState<string[]>([])

  // 排他グループ候補を集約 (global + server-scope 両方の既存プロファイルから)
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const results = await Promise.allSettled([
          schedulerApi.listProfiles(),
          ...((servers || [])
            .map((s) => s?.id)
            .filter(Boolean) as string[]).map((sid) =>
            schedulerApi.listProfiles(sid),
          ),
        ])
        if (cancelled) return
        const all: any[] = []
        for (const r of results) {
          if (r.status === 'fulfilled') {
            const data = r.value?.data
            if (Array.isArray(data)) all.push(...data)
          }
        }
        setProfileGroups(extractGroups(all))
      } catch {
        if (!cancelled) setProfileGroups([])
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [servers])

  // ユーザー定義タグ (ServerTag) を全サーバー横断で集約
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        // バックエンドの集約 API (/api/servers/tags) を優先利用してリクエスト数を削減。
        const res = await serverTagApi.listAll()
        if (cancelled) return
        if (Array.isArray(res.data)) {
          setCustomTags((res.data as string[]).filter(Boolean))
          return
        }
      } catch {
        // 集約 API が無い古いバックエンドへのフォールバック: サーバー個別 GET で集約。
      }
      try {
        const ids = (servers || []).map((s) => s?.id).filter(Boolean) as string[]
        const results = await Promise.allSettled(
          ids.map((sid) => serverTagApi.listForServer(sid)),
        )
        if (cancelled) return
        const names = new Set<string>()
        for (const r of results) {
          if (r.status === 'fulfilled' && Array.isArray(r.value?.data)) {
            for (const tag of r.value.data) {
              if (tag?.name) names.add(String(tag.name))
            }
          }
        }
        setCustomTags(Array.from(names).sort())
      } catch {
        if (!cancelled) setCustomTags([])
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [servers])

  const serverTagGroups = useMemo<ServerTagGroups>(() => {
    const types = new Set<string>()
    for (const s of servers || []) {
      if (s?.server_type) types.add(String(s.server_type))
    }
    return {
      typeTags: Array.from(types).sort(),
      statusTags: [...FIXED_STATUS_TAGS],
      customTags: Array.from(new Set(customTags)).sort(),
    }
  }, [servers, customTags])

  const serverTags = useMemo<string[]>(() => {
    const all = new Set<string>([
      ...serverTagGroups.typeTags,
      ...serverTagGroups.statusTags,
      ...serverTagGroups.customTags,
    ])
    return Array.from(all).sort()
  }, [serverTagGroups])

  return { exclusiveGroups: profileGroups, serverTags, serverTagGroups }
}

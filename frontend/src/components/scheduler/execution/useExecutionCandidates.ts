/**
 * 実行制御タブの「排他グループ」「対象サーバータグ」「除外サーバータグ」プルダウン
 * 候補をかき集めるカスタムフック。
 *
 * - 排他グループ候補: 既存スケジューラプロファイル一覧 (server-scope / global-scope)
 *   から `execution.exclusive_group` の実値を集計する。重複排除 + ソート。
 * - サーバータグ候補: props.servers の server_type / status を実在タグとして扱う。
 *
 * 値が空のときは「未指定」(空文字) を ExclusiveGroupPicker 側で選べるようにする。
 */
'use client'
import { useEffect, useMemo, useState } from 'react'
import { schedulerApi } from '@/lib/api'

export interface ExecutionCandidates {
  exclusiveGroups: string[]
  serverTags: string[]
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

  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        // global / server-scope の両方をマージ。失敗してもベストエフォート。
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

  const serverTags = useMemo<string[]>(() => {
    const set = new Set<string>()
    for (const s of servers || []) {
      if (s?.server_type) set.add(String(s.server_type))
      if (s?.status) set.add(String(s.status))
    }
    return Array.from(set).sort()
  }, [servers])

  return { exclusiveGroups: profileGroups, serverTags }
}

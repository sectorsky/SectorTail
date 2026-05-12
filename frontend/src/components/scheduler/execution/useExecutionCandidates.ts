/**
 * 実行制御タブの「排他グループ」「対象サーバータグ」「除外サーバータグ」プルダウン
 * 候補をかき集めるカスタムフック。
 *
 * - 排他グループ候補: 既存スケジューラプロファイル一覧 (server-scope / global-scope)
 *   から `execution.exclusive_group` の実値を集計する。重複排除 + ソート。
 * - サーバータグ候補: 以下の 3 種を「分類」して返す。
 *     ・typeTags  : 実在サーバーの server_type から自動収集 (paper / forge 等)
 *     ・statusTags: ステータスを表すタグ。現時点で該当サーバーがなくても
 *                   常に固定セットを表示する (running / stopped / starting /
 *                   stopping / crashed / lost)。
 *     ・customTags: 各サーバーの設定画面から手動追加されたユーザー定義タグ。
 *
 * [今回修正]
 *  ・ステータス系タグを「現在その状態のサーバーがあるかどうか」に依らず
 *    常に候補として出すよう、固定セットを導入。
 *  ・タグの種類ごとに分類して返すよう ExecutionCandidates の型を拡張。
 *  ・各サーバーの手動タグ (ServerTag) を非同期に取得し、customTags に集約する。
 *
 * 後方互換のため、フラットな `serverTags` も合わせて返す。
 */
'use client'
import { useEffect, useMemo, useState } from 'react'
import { schedulerApi, serverTagApi } from '@/lib/api'

/** ステータス系の固定タグ。type/index.ts の ServerStatus と整合させる。 */
export const FIXED_STATUS_TAGS: readonly string[] = [
  'running',
  'stopped',
  'starting',
  'stopping',
  'crashed',
  'lost',
] as const

export interface ServerTagGroups {
  /** server_type 由来 (paper / forge / fabric / vanilla / bedrock 等) */
  typeTags: string[]
  /** ステータス系の固定タグ (常時表示) */
  statusTags: string[]
  /** サーバー設定画面で手動追加された ServerTag.name (ユニーク) */
  customTags: string[]
}

export interface ExecutionCandidates {
  exclusiveGroups: string[]
  /** 後方互換: 全てのタグをフラットに重複排除した配列 */
  serverTags: string[]
  /** 分類済みタグ群 (TagSelector で見出し表示するために使う) */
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

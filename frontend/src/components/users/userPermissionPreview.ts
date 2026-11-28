// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure calculation helpers and source badge mappings for user effective permission previews.
 * JA: ユーザー実効権限プレビューの計算ロジックおよび付与元バッジスタイル定義。
 */
import type { EffectivePermission, UserPermissionGrant } from '@/types'
import type { PendingUserGrantPayload } from '@/components/users/UserGrantForm'

export const SOURCE_BADGE_MAP: Record<string, { key: string; cls: string }> = {
  admin: { key: 'users.effective_source_admin', cls: 'bg-purple-100 dark:bg-purple-900/30 text-purple-700 dark:text-dream-neon-purple' },
  disabled: { key: 'users.effective_source_disabled', cls: 'bg-gray-200 dark:bg-dream-bg text-gray-600 dark:text-gray-400' },
  role: { key: 'users.effective_source_role', cls: 'bg-pastel-blue/30 text-blue-700 dark:text-dream-neon-blue' },
  grant_allow: { key: 'users.effective_source_grant_allow', cls: 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300' },
  grant_deny: { key: 'users.effective_source_grant_deny', cls: 'bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300' },
  group_role: { key: 'users.effective_source_group_role', cls: 'bg-cyan-100 dark:bg-cyan-900/30 text-cyan-700 dark:text-cyan-300' },
  group_grant_allow: { key: 'users.effective_source_group_grant_allow', cls: 'bg-teal-100 dark:bg-teal-900/30 text-teal-700 dark:text-teal-300' },
  group_grant_deny: { key: 'users.effective_source_group_grant_deny', cls: 'bg-orange-100 dark:bg-orange-900/30 text-orange-700 dark:text-orange-300' },
  none: { key: 'users.effective_source_none', cls: 'bg-gray-100 dark:bg-dream-surface text-gray-500 dark:text-gray-400' },
}

/**
 * EN: Combines saved grants and staged additions/deletions to compute an effective permission preview.
 * JA: 保存済み権限とステージングされた追加・削除を合成して実効権限プレビューを算出。
 */
export function computeMergedEffective(
  effective: EffectivePermission[],
  grants: UserPermissionGrant[],
  pendingAdds: PendingUserGrantPayload[],
  pendingDeletes: Set<string>,
  dirty: boolean,
  isAdminUser: boolean,
): EffectivePermission[] {
  if (!dirty) return effective
  const remaining = grants.filter(g => !pendingDeletes.has(g.id))
  return effective.map(ep => {
    const adds = pendingAdds.filter(p => p.permission_key === ep.key)
    const rel = remaining.filter(g => g.permission_key === ep.key)
    const originalCount = grants.filter(g => g.permission_key === ep.key).length
    if (adds.length === 0 && rel.length === originalCount) return ep

    const combined = [
      ...rel.map(g => ({ effect: g.effect, server_id: g.server_id ?? null })),
      ...adds.map(a => ({ effect: a.effect, server_id: a.server_id })),
    ]
    const globalDeny = combined.some(g => g.effect === 'deny' && !g.server_id)
    const globalAllow = combined.some(g => g.effect === 'allow' && !g.server_id)
    const allowSids = Array.from(new Set(combined.filter(g => g.effect === 'allow' && g.server_id).map(g => g.server_id as string))).sort()
    const denySids = Array.from(new Set(combined.filter(g => g.effect === 'deny' && g.server_id).map(g => g.server_id as string))).sort()

    let { allowed, source } = ep
    if (!isAdminUser) {
      if (globalDeny) { allowed = false; source = 'grant_deny' }
      else if (globalAllow) { allowed = true; source = 'grant_allow' }
      else if (ep.role_allowed) { allowed = true; source = 'role' }
      else if (allowSids.length > 0) { allowed = true; source = 'grant_allow' }
      else { allowed = false; source = 'none' }
    }

    return {
      ...ep,
      allowed,
      source,
      grant: combined.length > 0
        ? {
            global_effect: globalDeny ? ('deny' as const) : globalAllow ? ('allow' as const) : null,
            allow_server_ids: allowSids,
            deny_server_ids: denySids,
          }
        : null,
    }
  })
}

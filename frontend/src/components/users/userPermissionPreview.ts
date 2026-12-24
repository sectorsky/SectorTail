// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Works out what a user can do with the changes on screen, before they are saved.
 * JA: 画面での変更を保存する前に、保存後にできることを計算する。
 */
import type { EffectivePermission, UserPermissionGrant } from '@/types'
import type { GrantDraft } from '@/components/rbac/grantTypes'

/**
 * EN: Combines saved grants and staged additions/deletions to compute an effective permission preview.
 * JA: 保存済み権限とステージングされた追加・削除を合成して実効権限プレビューを算出。
 */
export function computeMergedEffective(
  effective: EffectivePermission[],
  grants: UserPermissionGrant[],
  pendingAdds: GrantDraft[],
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

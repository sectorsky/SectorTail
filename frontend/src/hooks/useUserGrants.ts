'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Individual permissions of one user, with changes held back until the user is saved.
 * JA: 1 人のユーザーの個別の権限。変更はユーザーを保存するまで手元に置いておく。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import type { GrantDraft, PendingGrant, ServerOption } from '@/components/rbac/grantTypes'
import { computeMergedEffective } from '@/components/users/userPermissionPreview'
import { useI18n } from '@/contexts/I18nContext'
import { roleApi, serverApi, userApi } from '@/lib/api'
import { toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { EffectivePermission, Permission, UserPermissionGrant } from '@/types'

export function useUserGrants(userId: string, isAdminUser: boolean) {
  const { t } = useI18n()
  const [saved, setSaved] = useState<UserPermissionGrant[]>([])
  const [effective, setEffective] = useState<EffectivePermission[]>([])
  const [permissions, setPermissions] = useState<Permission[]>([])
  const [servers, setServers] = useState<ServerOption[]>([])
  const [loaded, setLoaded] = useState(false)
  const [pending, setPending] = useState<PendingGrant[]>([])
  const [removed, setRemoved] = useState<Set<string>>(new Set())
  const nextId = useRef(0)

  const load = useCallback(async () => {
    try {
      const [grants, result, master, list] = await Promise.all([
        userApi.listPermissionGrants(userId),
        userApi.effectivePermissions(userId),
        roleApi.permissions(),
        serverApi.list(),
      ])
      setSaved(grants.data)
      setEffective(result.data.permissions || [])
      setPermissions(master.data)
      setServers(list.data)
    } catch {
      toast.error(t('grants.load_error'))
    } finally {
      setLoaded(true)
    }
  }, [t, userId])
  useEffect(() => { void load() }, [load])

  const dirty = pending.length > 0 || removed.size > 0
  const results = useMemo(
    () => computeMergedEffective(effective, saved, pending, removed, dirty, isAdminUser),
    [dirty, effective, isAdminUser, pending, removed, saved],
  )

  /** EN: Resolves to false when something could not be saved. JA: 保存できないものがあった場合は false を返す。 */
  const persist = async (): Promise<boolean> => {
    if (!dirty) return true
    try {
      for (const id of removed) await userApi.deletePermissionGrant(userId, id)
      for (const { permission_key, effect, server_id, expires_at, reason } of pending) {
        await userApi.upsertPermissionGrant(userId, { permission_key, effect, server_id, expires_at, reason })
      }
      setPending([])
      setRemoved(new Set())
      await load()
      return true
    } catch (err) {
      toast.error(extractErrorMessage(err, t('grants.save_error'), t))
      return false
    }
  }

  return {
    loaded,
    dirty,
    results,
    persist,
    editor: {
      permissions,
      servers,
      saved,
      pending,
      removed,
      onAdd: (draft: GrantDraft) => {
        nextId.current += 1
        setPending((current) => [...current, { tempId: `pending-${nextId.current}`, ...draft }])
      },
      onToggleRemoved: (id: string) => setRemoved((current) => toggled(current, id)),
      onDiscard: (tempId: string) => setPending((current) => current.filter((item) => item.tempId !== tempId)),
    },
  }
}

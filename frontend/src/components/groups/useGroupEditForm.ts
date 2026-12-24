'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Everything entered for one group, saved together. Only the parts that changed are sent.
 * JA: 1 つのグループの入力内容をまとめて保存する。変わった部分だけを送信する。
 */
import { useMemo, useRef, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import type { GrantDraft, PendingGrant } from '@/components/rbac/grantTypes'
import type { PermissionResult } from '@/components/rbac/PermissionResultList'
import { useI18n } from '@/contexts/I18nContext'
import { groupApi } from '@/lib/api'
import { sameSet, toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { Group, Role } from '@/types'

interface UseGroupEditFormArgs {
  group: Group | null
  roles: Role[]
  canUpdate: boolean
  onSaved: () => void
}

const ids = (items?: { id: string }[]) => new Set((items ?? []).map((item) => item.id))

export function useGroupEditForm({ group, roles, canUpdate, onSaved }: UseGroupEditFormArgs) {
  const { t } = useI18n()
  const [name, setName] = useState(group?.name || '')
  const [description, setDescription] = useState(group?.description || '')
  const [members, setMembers] = useState<Set<string>>(() => ids(group?.members))
  const [roleIds, setRoleIds] = useState<Set<string>>(() => ids(group?.roles))
  const [pending, setPending] = useState<PendingGrant[]>([])
  const [removed, setRemoved] = useState<Set<string>>(new Set())
  const [submitting, setSubmitting] = useState(false)
  const nextId = useRef(0)
  const saved = useMemo(() => group?.permission_grants ?? [], [group])

  const basicChanged = name !== (group?.name || '') || description !== (group?.description || '')
  const membersChanged = !sameSet(members, ids(group?.members))
  const rolesChanged = !sameSet(roleIds, ids(group?.roles))
  const dirty = basicChanged || membersChanged || rolesChanged || pending.length > 0 || removed.size > 0

  const results = useMemo<PermissionResult[]>(() => {
    const found = new Map<string, PermissionResult['source']>()
    for (const role of roles) if (roleIds.has(role.id)) for (const key of role.permissions ?? []) found.set(key, 'role')
    const grants = [...saved.filter((grant) => grant.is_active && !removed.has(grant.id)), ...pending]
    for (const grant of grants) found.set(grant.permission_key, grant.effect === 'deny' ? 'grant_deny' : 'grant_allow')
    return [...found].map(([key, source]) => ({ key, source, allowed: source !== 'grant_deny' })).sort((a, b) => a.key.localeCompare(b.key))
  }, [pending, removed, roleIds, roles, saved])

  const addGrants = async (groupId: string) => {
    for (const { permission_key, effect, server_id, expires_at, reason } of pending) {
      await groupApi.upsertPermissionGrant(groupId, { permission_key, effect, server_id, expires_at, reason })
    }
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    try {
      if (!group) {
        const { data } = await groupApi.create({ name, description, member_ids: [...members], role_ids: [...roleIds] })
        if (data?.id) await addGrants(data.id)
        toast.success(t('groups.create_success'))
      } else {
        if (canUpdate && basicChanged) await groupApi.update(group.id, { name, description })
        if (membersChanged) await groupApi.setMembers(group.id, [...members])
        if (rolesChanged) await groupApi.setRoles(group.id, [...roleIds])
        for (const id of removed) await groupApi.deletePermissionGrant(group.id, id)
        await addGrants(group.id)
        toast.success(t('groups.update_success'))
      }
      onSaved()
    } catch (err) {
      toast.error(extractErrorMessage(err, t(group ? 'groups.update_error' : 'groups.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return {
    name,
    setName,
    description,
    setDescription,
    members,
    toggleMember: (id: string) => setMembers((current) => toggled(current, id)),
    roleIds,
    toggleRole: (id: string) => setRoleIds((current) => toggled(current, id)),
    submitting,
    dirty,
    results,
    submit,
    grants: {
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

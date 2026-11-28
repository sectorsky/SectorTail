'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Stateful form hook managing group metadata staging, dirty tracking, and batched persistence.
 * JA: グループ編集モーダルの入力状態、変更検知、および一括保存処理を提供するカスタムフック。
 */
import { useMemo, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { groupApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
import type { PendingGroupGrant } from '@/components/groups/GroupGrantForm'
import type { Group, Role } from '@/types'

interface UseGroupEditFormArgs {
  group: Group | null
  roles: Role[]
  canUpdate: boolean
  onSaved: () => void
}

/**
 * EN: Encapsulates staged members, roles, grants, preview synthesis, and atomic save submission.
 * JA: グループ基本情報・メンバー・ロール・個別権限のステージングおよび一括保存ロジックを分離。
 */
export function useGroupEditForm({ group, roles, canUpdate, onSaved }: UseGroupEditFormArgs) {
  const { t } = useI18n()
  const [name, setName] = useState(group?.name || '')
  const [description, setDescription] = useState(group?.description || '')
  const [submitting, setSubmitting] = useState(false)
  const [selectedMembers, setSelectedMembers] = useState<Set<string>>(
    () => new Set((group?.members || []).map(m => m.id)),
  )
  const [selectedRoles, setSelectedRoles] = useState<Set<string>>(
    () => new Set((group?.roles || []).map(r => r.id)),
  )
  const [pendingAdds, setPendingAdds] = useState<PendingGroupGrant[]>([])
  const [pendingDeletes, setPendingDeletes] = useState<Set<string>>(new Set())
  const tempIdSeq = useRef(0)

  const isCreateMode = !group
  const canEditBasic = isCreateMode || canUpdate

  const visibleGrants = useMemo(
    () => (group?.permission_grants || []).filter(g => !pendingDeletes.has(g.id)),
    [group, pendingDeletes],
  )

  const effectivePreview = useMemo(() => {
    const map = new Map<string, 'role' | 'grant_allow' | 'grant_deny'>()
    for (const r of roles) {
      if (!selectedRoles.has(r.id)) continue
      for (const k of r.permissions || []) map.set(k, 'role')
    }
    for (const g of visibleGrants) {
      if (!g.is_active) continue
      map.set(g.permission_key, g.effect === 'deny' ? 'grant_deny' : 'grant_allow')
    }
    for (const p of pendingAdds) {
      map.set(p.permission_key, p.effect === 'deny' ? 'grant_deny' : 'grant_allow')
    }
    return Array.from(map.entries())
      .map(([key, source]) => ({ key, source }))
      .sort((a, b) => a.key.localeCompare(b.key))
  }, [roles, selectedRoles, visibleGrants, pendingAdds])

  const dirty = useMemo(() => {
    if (pendingAdds.length > 0 || pendingDeletes.size > 0) return true
    if (name !== (group?.name || '') || description !== (group?.description || '')) return true
    const curMembers = new Set((group?.members || []).map(m => m.id))
    if (curMembers.size !== selectedMembers.size || Array.from(selectedMembers).some(id => !curMembers.has(id))) {
      return true
    }
    const curRoles = new Set((group?.roles || []).map(r => r.id))
    return curRoles.size !== selectedRoles.size || Array.from(selectedRoles).some(id => !curRoles.has(id))
  }, [group, name, description, selectedMembers, selectedRoles, pendingAdds, pendingDeletes])

  const stageAdd = (grant: Omit<PendingGroupGrant, 'tempId'>) => {
    tempIdSeq.current += 1
    setPendingAdds(prev => [...prev, { tempId: `pending-${tempIdSeq.current}`, ...grant }])
  }

  const unstageAdd = (tempId: string) => setPendingAdds(prev => prev.filter(p => p.tempId !== tempId))
  const markDelete = (grantId: string) => setPendingDeletes(prev => new Set(prev).add(grantId))

  const submitAll = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      if (isCreateMode) {
        const res = await groupApi.create({
          name,
          description,
          member_ids: Array.from(selectedMembers),
          role_ids: Array.from(selectedRoles),
        })
        const created = res?.data as Group | undefined
        if (created?.id) {
          for (const p of pendingAdds) {
            await groupApi.upsertPermissionGrant(created.id, {
              permission_key: p.permission_key,
              effect: p.effect,
              server_id: p.server_id,
              expires_at: p.expires_at,
              reason: p.reason,
            })
          }
        }
        toast.success(t('groups.create_success'))
      } else if (group) {
        const basicChanged = name !== (group.name || '') || description !== (group.description || '')
        if (canEditBasic && basicChanged) await groupApi.update(group.id, { name, description })
        const curMembers = new Set((group.members || []).map(m => m.id))
        if (curMembers.size !== selectedMembers.size || Array.from(selectedMembers).some(id => !curMembers.has(id))) {
          await groupApi.setMembers(group.id, Array.from(selectedMembers))
        }
        const curRoles = new Set((group.roles || []).map(r => r.id))
        if (curRoles.size !== selectedRoles.size || Array.from(selectedRoles).some(id => !curRoles.has(id))) {
          await groupApi.setRoles(group.id, Array.from(selectedRoles))
        }
        for (const grantId of Array.from(pendingDeletes)) {
          await groupApi.deletePermissionGrant(group.id, grantId)
        }
        for (const p of pendingAdds) {
          await groupApi.upsertPermissionGrant(group.id, {
            permission_key: p.permission_key,
            effect: p.effect,
            server_id: p.server_id,
            expires_at: p.expires_at,
            reason: p.reason,
          })
        }
        toast.success(t('groups.update_success'))
      }
      onSaved()
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, isCreateMode ? t('groups.create_error') : t('groups.update_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return {
    name,
    setName,
    description,
    setDescription,
    submitting,
    selectedMembers,
    setSelectedMembers,
    selectedRoles,
    setSelectedRoles,
    pendingAdds,
    visibleGrants,
    effectivePreview,
    dirty,
    isCreateMode,
    canEditBasic,
    stageAdd,
    unstageAdd,
    markDelete,
    submitAll,
  }
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Groups, which give the same roles to several people at once.
 * JA: 複数の人に同じロールをまとめて付ける「グループ」の管理画面。
 */
import { useCallback, useEffect, useState } from 'react'
import { Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import GroupEditModal from '@/components/groups/GroupEditModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AccessCard from '@/components/rbac/AccessCard'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAccessMaster } from '@/hooks/useAccessMaster'
import { groupApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { Group } from '@/types'

export default function GroupsPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const master = useAccessMaster()
  const [groups, setGroups] = useState<Group[] | null>(null)
  const [editor, setEditor] = useState<{ group: Group | null } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Group | null>(null)
  const [deleting, setDeleting] = useState(false)
  const canUpdate = hasPermission('group.update')
  const canManageMembers = hasPermission('group.manage_members')
  const canGrant = hasPermission('group.grant')

  const load = useCallback(async () => {
    try {
      setGroups((await groupApi.list()).data)
    } catch (err) {
      setGroups((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('groups.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  // EN: The list only holds counts, so the members and roles are fetched before editing.
  // JA: 一覧には件数しかないため、編集する前にメンバーとロールを取得する。
  const edit = async (group: Group) => {
    try {
      setEditor({ group: (await groupApi.get(group.id)).data })
    } catch (err) {
      toast.error(extractErrorMessage(err, t('groups.load_error'), t))
    }
  }
  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await groupApi.remove(deleteTarget.id)
      toast.success(t('groups.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('groups.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <AppLayout requiredPermission="group.read" title={t('nav.admin_group_access')} maxWidth="form">
      <div className="space-y-5">
        <AccessManagementTabs
          active="groups"
          actions={hasPermission('group.create') && (
            <button type="button" onClick={() => setEditor({ group: null })} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm"><Plus size={18} aria-hidden="true" /> {t('groups.add_group')}</button>
          )}
        />
        {!groups ? <LoadingSpinner className="py-12" /> : groups.length === 0 ? (
          <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('groups.no_groups')}</p>
        ) : (
          <ul className="space-y-4">
            {groups.map((group) => (
              <AccessCard
                key={group.id}
                name={group.name}
                description={group.description}
                facts={[
                  { label: t('groups.members'), value: t('rbac.people', { count: group.member_count ?? 0 }) },
                  { label: t('groups.roles'), value: t('rbac.items', { count: group.role_count ?? 0 }) },
                ]}
                onEdit={canUpdate || canManageMembers || canGrant ? () => void edit(group) : undefined}
                menu={[{ key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => setDeleteTarget(group), hidden: !hasPermission('group.delete') }]}
              />
            ))}
          </ul>
        )}
      </div>

      {editor && (
        <GroupEditModal
          {...master}
          group={editor.group}
          canUpdate={canUpdate}
          canManageMembers={canManageMembers}
          canGrant={canGrant}
          onClose={() => setEditor(null)}
          onSaved={() => { setEditor(null); void load() }}
        />
      )}
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('groups.delete_title')}
        description={deleteTarget ? t('groups.delete_confirm_name', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  )
}

'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: User group administration page managing group memberships and collective permission grants.
 * JA: 所属メンバーシップおよび集団パーミッション付与を管理するユーザーグループ管理ページ。
 */
import { useCallback, useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Users, Trash2, Pencil } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import GroupEditModal, { type GroupTab } from '@/components/groups/GroupEditModal'
import { groupApi, roleApi, userApi, serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { extractErrorMessage } from '@/lib/utils'
import type { Group, Permission, Role, User } from '@/types'

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

/**
 * EN: Renders group management table and delegates multi-tab editing and modal delete confirmation.
 * JA: グループ一覧テーブルを描画し、詳細編集モーダルおよび削除確認モーダルを制御する。
 */
export default function GroupsPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [groups, setGroups] = useState<Group[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [roles, setRoles] = useState<Role[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<ServerOption[]>([])
  const [loading, setLoading] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<Group | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Group | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [activeTab, setActiveTab] = useState<GroupTab>('basic')

  const canCreate = hasPermission('group.create')
  const canUpdate = hasPermission('group.update')
  const canDelete = hasPermission('group.delete')
  const canManageMembers = hasPermission('group.manage_members')
  const canGrant = hasPermission('group.grant')
  const canEditAny = canUpdate || canManageMembers || canGrant

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await groupApi.list()
      setGroups(res.data as Group[])
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('groups.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    Promise.allSettled([userApi.list(), roleApi.list(), roleApi.permissions(), serverApi.list()])
      .then(([u, r, p, s]) => {
        if (u.status === 'fulfilled') setUsers(u.value.data as User[])
        if (r.status === 'fulfilled') setRoles(r.value.data as Role[])
        if (p.status === 'fulfilled') setPermMaster(p.value.data as Permission[])
        if (s.status === 'fulfilled') setServers(s.value.data as ServerOption[])
      })
      .catch(() => {})
  }, [])

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await groupApi.remove(deleteTarget.id)
      toast.success(t('groups.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('groups.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  const openEdit = async (g: Group) => {
    try {
      const res = await groupApi.get(g.id)
      setEditTarget(res.data as Group)
    } catch {
      setEditTarget(g)
    }
    setShowCreate(false)
    setActiveTab('basic')
  }

  return (
    <AppLayout requiredPermission="group.read" title={t('groups.title')} maxWidth="standard">
      <div className="space-y-4">
        <AccessManagementTabs active="groups" />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400">{t('groups.description')}</p>
          {canCreate && (
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => {
                setEditTarget(null)
                setShowCreate(true)
                setActiveTab('basic')
              }}
              className="btn-puffy ml-auto flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700"
            >
              <Plus size={14} /> {t('groups.add_group')}
            </motion.button>
          )}
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : groups.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('groups.no_groups')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead>
                  <tr className="text-left text-xs font-black text-gray-400 uppercase tracking-wider">
                    <th className="px-3 py-2">{t('groups.col_name')}</th>
                    <th className="px-3 py-2">{t('groups.col_description')}</th>
                    <th className="px-3 py-2">{t('groups.col_members')}</th>
                    <th className="px-3 py-2">{t('groups.col_roles')}</th>
                    <th className="px-3 py-2 text-right">{t('groups.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {groups.map(g => (
                    <tr key={g.id} className="border-t border-pastel-blue/10 dark:border-dream-border">
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">
                        <span className="inline-flex items-center gap-1.5">
                          <Users size={14} className="text-blue-400" />
                          {g.name}
                        </span>
                      </td>
                      <td className="max-w-[260px] truncate px-3 py-2 text-gray-600 dark:text-gray-300 xl:max-w-[460px] 2xl:max-w-[600px]" title={g.description || undefined}>
                        {g.description || <span className="text-gray-300 dark:text-gray-600">—</span>}
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{g.member_count}</td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{g.role_count}</td>
                      <td className="px-3 py-2 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canEditAny && (
                            <button
                              type="button"
                              onClick={() => void openEdit(g)}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface text-blue-500"
                              title={t('groups.edit_modal_title')}
                              aria-label={t('groups.edit_modal_title')}
                            >
                              <Pencil size={14} />
                            </button>
                          )}
                          {canDelete && (
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(g)}
                              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400"
                              title={t('groups.delete')}
                              aria-label={t('groups.delete')}
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <AnimatePresence>
        {(showCreate || editTarget) && (
          <GroupEditModal
            group={showCreate ? null : editTarget}
            users={users}
            roles={roles}
            permMaster={permMaster}
            servers={servers}
            activeTab={activeTab}
            setActiveTab={setActiveTab}
            canUpdate={canUpdate}
            canManageMembers={canManageMembers}
            canGrant={canGrant}
            onClose={() => {
              setShowCreate(false)
              setEditTarget(null)
            }}
            onSaved={() => {
              setShowCreate(false)
              setEditTarget(null)
              load()
            }}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('groups.delete')}
        description={deleteTarget ? t('groups.delete_confirm_name', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => {
          if (!deleting) setDeleteTarget(null)
        }}
      />
    </AppLayout>
  )
}

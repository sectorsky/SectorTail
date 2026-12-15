'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: User management administration page (/admin/users) for listing, filtering, creating, editing, and permission inspection.
 * JA: ユーザーアカウントの一覧表示、検索・フィルタリング、作成・編集、および実効権限確認を提供するユーザー管理画面 (/admin/users)。
 */

import { useCallback, useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import EffectivePermissionsModal, {
  type EffectivePermissionsTarget,
} from '@/components/security/EffectivePermissionsModal'
import { userApi } from '@/lib/api'
import { ArrowDown, ArrowUp, Plus, Search } from 'lucide-react'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { User } from '@/types'
import UserTable from '@/components/users/UserTable'
import CreateUserModal from '@/components/users/CreateUserModal'
import UserEditModal from '@/components/users/UserEditModal'

/**
 * EN: User management administration page component.
 * JA: ユーザー管理画面コンポーネント。
 */
export default function UsersPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [users, setUsers] = useState<User[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<User | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<User | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [inspectTarget, setInspectTarget] = useState<EffectivePermissionsTarget | null>(null)
  const [q, setQ] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sortBy, setSortBy] = useState('username')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  const canCreate = hasPermission('user.create')
  const canUpdate = hasPermission('user.update')
  const canDelete = hasPermission('user.delete')

  const load = useCallback(() => {
    return userApi
      .list({
        q: q || undefined,
        role: roleFilter || undefined,
        status: statusFilter || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
      })
      .then((r) => setUsers(r.data))
      .catch(() => {})
  }, [q, roleFilter, statusFilter, sortBy, sortDir])

  useEffect(() => { void load() }, [load])

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await userApi.delete(deleteTarget.id)
      toast.success(t('users.delete_success'))
      setDeleteTarget(null)
      void load()
    } catch (e: any) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, t('users.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  const SORT_KEYS: { key: string; i18nKey: string }[] = [
    { key: 'username', i18nKey: 'users.sort_username' },
    { key: 'display_name', i18nKey: 'users.sort_display_name' },
    { key: 'role', i18nKey: 'users.sort_account_type' },
    { key: 'is_active', i18nKey: 'users.sort_is_active' },
    { key: 'permission_level', i18nKey: 'users.sort_permission_level' },
    { key: 'last_login', i18nKey: 'users.sort_last_login' },
    { key: 'created_at', i18nKey: 'users.sort_created_at' },
    { key: 'updated_at', i18nKey: 'users.sort_updated_at' },
  ]
  const selectCls =
    'px-3 py-2 rounded-xl border-2 border-pastel-blue/40 bg-white dark:border-dream-border ' +
    'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none'

  return (
    <AppLayout title={t('users.title')} maxWidth="standard">
      <div className="space-y-4">
        <AccessManagementTabs active="users" />
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[180px] flex-1">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={t('users.search_placeholder')}
              className={`${selectCls} w-full pl-8`}
            />
          </div>
          <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_account_type_all')}</option>
            <option value="admin">{t('users.account_type_admin')}</option>
            <option value="user">{t('users.account_type_user')}</option>
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className={selectCls}>
            <option value="">{t('users.filter_status_all')}</option>
            <option value="active">{t('users.active')}</option>
            <option value="disabled">{t('users.inactive')}</option>
          </select>
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className={selectCls}>
            {SORT_KEYS.map(({ key, i18nKey }) => (
              <option key={key} value={key}>{t(i18nKey)}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))}
            className={`${selectCls} flex items-center gap-1`}
            aria-label={sortDir === 'asc' ? t('users.sort_asc') : t('users.sort_desc')}
            title={sortDir === 'asc' ? t('users.sort_asc') : t('users.sort_desc')}
          >
            {sortDir === 'asc' ? <ArrowUp size={14} /> : <ArrowDown size={14} />}
          </button>

          {canCreate && (
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => setShowCreate(true)}
              className="btn-puffy ml-auto flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700"
            >
              <Plus size={14} /> {t('users.add_user')}
            </motion.button>
          )}
        </div>

        <div className="card-puffy p-4">
          <UserTable
            users={users}
            onEdit={setEditTarget}
            onDelete={setDeleteTarget}
            onInspectPermissions={(u) =>
              setInspectTarget({ mode: 'user', userId: u.id, username: u.display_name || u.username })
            }
            canUpdate={canUpdate}
            canDelete={canDelete}
          />
        </div>
      </div>

      <AnimatePresence>
        {showCreate && <CreateUserModal onClose={() => setShowCreate(false)} onCreated={load} />}
        {editTarget && <UserEditModal user={editTarget} onClose={() => setEditTarget(null)} onSaved={load} />}
        {inspectTarget && (
          <EffectivePermissionsModal
            target={inspectTarget}
            onClose={() => setInspectTarget(null)}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('users.delete_confirm')}
        description={deleteTarget ? t('users.delete_confirm_name', { name: deleteTarget.username }) : ''}
        confirmLabel={t('common.delete')}
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </AppLayout>
  )
}

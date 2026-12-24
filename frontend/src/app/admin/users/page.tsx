'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Accounts that can sign in to SectorTail.
 * JA: SectorTail にログインできるアカウントの管理画面。
 */
import { useCallback, useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, Plus, Search, SlidersHorizontal } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import EffectivePermissionsModal, { type EffectivePermissionsTarget } from '@/components/security/EffectivePermissionsModal'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import CreateUserModal from '@/components/users/CreateUserModal'
import UserEditModal from '@/components/users/UserEditModal'
import UserList from '@/components/users/UserList'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
import { cn, extractErrorMessage } from '@/lib/utils'
import type { User } from '@/types'

const SORTS = [
  ['username', 'users.sort_username'],
  ['display_name', 'users.sort_display_name'],
  ['role', 'users.sort_account_type'],
  ['is_active', 'users.sort_is_active'],
  ['permission_level', 'users.sort_permission_level'],
  ['last_login', 'users.sort_last_login'],
  ['created_at', 'users.sort_created_at'],
  ['updated_at', 'users.sort_updated_at'],
] as const

export default function UsersPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const [users, setUsers] = useState<User[] | null>(null)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<User | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<User | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [inspecting, setInspecting] = useState<EffectivePermissionsTarget | null>(null)
  const [query, setQuery] = useState('')
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [sortBy, setSortBy] = useState('username')
  const [ascending, setAscending] = useState(true)
  const activeFilters = [role, status].filter(Boolean).length

  const load = useCallback(async () => {
    try {
      const { data } = await userApi.list({ q: query || undefined, role: role || undefined, status: status || undefined, sort_by: sortBy, sort_dir: ascending ? 'asc' : 'desc' })
      setUsers(data)
    } catch (err) {
      setUsers((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('users.load_error'), t))
    }
  }, [ascending, query, role, sortBy, status, t])
  useEffect(() => { void load() }, [load])

  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await userApi.delete(deleteTarget.id)
      toast.success(t('users.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('users.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <AppLayout requiredPermission="user.read" title={t('nav.admin_group_access')} maxWidth="form">
      <div className="space-y-5">
        <AccessManagementTabs
          active="users"
          actions={hasPermission('user.create') && (
            <button type="button" onClick={() => setCreating(true)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm">
              <Plus size={18} aria-hidden="true" /> {t('users.add_user')}
            </button>
          )}
        />
        <div className="space-y-3">
          <div className="flex gap-2.5">
            <div className="relative min-w-0 flex-1">
              <Search size={18} aria-hidden="true" className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
              <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} aria-label={t('users.search_placeholder')} placeholder={t('users.search_placeholder')} className={cn(INPUT_CLASS, 'pl-11')} />
            </div>
            <button type="button" aria-expanded={filtersOpen} onClick={() => setFiltersOpen((open) => !open)} className="btn-plain inline-flex min-h-11 shrink-0 items-center gap-2 px-4 text-sm">
              <SlidersHorizontal size={17} aria-hidden="true" />
              <span className="hidden sm:inline">{t('users.filter')}</span>
              {activeFilters > 0 && <span className="rounded-full bg-pastel-pink px-2 text-xs font-black leading-5 text-ink">{activeFilters}</span>}
            </button>
          </div>
          {filtersOpen && (
            <div className="grid gap-4 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60 sm:grid-cols-3">
              <Field label={t('users.account_type')}>
                <select value={role} onChange={(event) => setRole(event.target.value)} className={INPUT_CLASS}>
                  <option value="">{t('users.filter_all')}</option>
                  <option value="admin">{t('users.account_type_admin')}</option>
                  <option value="user">{t('users.account_type_user')}</option>
                </select>
              </Field>
              <Field label={t('users.status')}>
                <select value={status} onChange={(event) => setStatus(event.target.value)} className={INPUT_CLASS}>
                  <option value="">{t('users.filter_all')}</option>
                  <option value="active">{t('users.active')}</option>
                  <option value="disabled">{t('users.inactive')}</option>
                </select>
              </Field>
              <div className="flex items-end gap-2">
                <Field label={t('users.sort')} className="min-w-0 flex-1">
                  <select value={sortBy} onChange={(event) => setSortBy(event.target.value)} className={INPUT_CLASS}>
                    {SORTS.map(([key, label]) => <option key={key} value={key}>{t(label)}</option>)}
                  </select>
                </Field>
                <button type="button" onClick={() => setAscending((value) => !value)} aria-label={t(ascending ? 'users.sort_asc' : 'users.sort_desc')} title={t(ascending ? 'users.sort_asc' : 'users.sort_desc')} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-0">
                  {ascending ? <ArrowUp size={18} aria-hidden="true" /> : <ArrowDown size={18} aria-hidden="true" />}
                </button>
              </div>
            </div>
          )}
        </div>
        {users ? (
          <UserList
            users={users}
            canUpdate={hasPermission('user.update')}
            canDelete={hasPermission('user.delete')}
            onEdit={setEditing}
            onDelete={setDeleteTarget}
            onInspect={(user) => setInspecting({ mode: 'user', userId: user.id, username: user.display_name || user.username })}
          />
        ) : <LoadingSpinner className="py-12" />}
      </div>

      {creating && <CreateUserModal onClose={() => setCreating(false)} onCreated={() => void load()} />}
      {editing && <UserEditModal user={editing} onClose={() => setEditing(null)} onSaved={() => void load()} />}
      <EffectivePermissionsModal target={inspecting} onClose={() => setInspecting(null)} />
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('users.delete_title')}
        description={deleteTarget ? t('users.delete_confirm_name', { name: deleteTarget.username }) : ''}
        confirmLabel={t('common.delete')}
        loading={deleting}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </AppLayout>
  )
}
